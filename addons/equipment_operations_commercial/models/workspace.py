from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class BillingWorkspace(models.TransientModel):
    _inherit = 'equipment.operation.dashboard'

    billing_workspace = fields.Json(compute='_compute_billing_workspace',
        groups='equipment_operations_commercial.group_commercial,equipment_operations_account.group_finance_viewer')

    def _require_billing_workspace(self):
        self.ensure_one()
        self.check_access('read')
        if not self.env.su and not (self.env.user.has_group('equipment_operations_commercial.group_commercial')
                or self.env.user.has_group('equipment_operations_account.group_finance_viewer')):
            raise AccessError(_('Equipment billing or financial authorization is required.'))

    def _pending_billing_lines_domain(self):
        return [('order_id.state', '=', 'sale'), ('qty_to_invoice', '>', 0),
                ('equipment_operation_log_id.state', '=', 'approved')] + [
            ('equipment_operation_log_id.' + key, op, value) for key, op, value in self._log_period_domain()]

    def _billing_invoice_ids(self, include_period=True):
        self.ensure_one()
        self.env['account.move'].check_access('read')
        self.env['account.move.line'].check_access('read')
        domain = [('company_id', '=', self.company_id.id), ('move_id.move_type', 'in', ['out_invoice', 'out_refund']),
            ('equipment_operation_equipment_id', '!=', False), ('equipment_revenue_kind', '=', 'service')]
        if include_period:
            domain += [('move_id.date', '>=', self.date_from), ('move_id.date', '<=', self.date_to)]
        sites = self.env.user.equipment_location_ids.ids
        if sites:
            domain.append(('equipment_operation_order_id.location_id', 'child_of', sites))
        if self.location_id:
            domain.append(('equipment_operation_order_id.location_id', 'child_of', self.location_id.id))
        if self.equipment_id:
            domain.append(('equipment_operation_equipment_id', '=', self.equipment_id.id))
        domain.extend(('equipment_operation_order_id.request_id.' + key, op, value) for key, op, value in self._request_filters())
        if self.operator_id:
            domain.append(('sale_line_ids.equipment_operation_log_id.operator_id', '=', self.operator_id.id))
        # All dimensions match the same invoice line. Never combine conditions
        # from different lines of a mixed invoice to infer a matching service.
        return [move.id for move, in self.env['account.move.line']._read_group(domain, ['move_id'], [])]

    @api.depends('company_id', 'location_id', 'equipment_id', 'date_from', 'date_to',
                 'operator_id', 'customer_id', 'activity_scope_filtered', 'perspective')
    def _compute_billing_workspace(self):
        commercial = self.env.su or self.env.user.has_group('equipment_operations_commercial.group_commercial')
        invoice_access = self.env['account.move'].has_access('read') and self.env['account.move.line'].has_access('read')
        for dashboard in self:
            if dashboard.perspective not in ('executive', 'commercial', 'finance'):
                dashboard.billing_workspace = False
                continue
            invoice_ids = dashboard._billing_invoice_ids() if invoice_access else []
            def count(kind, state):
                return self.env['account.move'].search_count([('id', 'in', invoice_ids),
                    ('move_type', '=', kind), ('state', '=', state)]) if invoice_access else None
            dashboard.billing_workspace = {'invoice_access': invoice_access, 'cards': [
                {'key': 'pending', 'label': _('Approved Services Ready for Invoicing'), 'value': self.env['sale.order.line'].search_count(dashboard._pending_billing_lines_domain()) if commercial else None, 'icon': 'fa-file-text-o'},
                {'key': 'draft', 'label': _('Draft Equipment Customer Invoices'), 'value': count('out_invoice', 'draft'), 'icon': 'fa-pencil-square-o'},
                {'key': 'posted', 'label': _('Posted Equipment Customer Invoices'), 'value': count('out_invoice', 'posted'), 'icon': 'fa-check-circle'},
                {'key': 'credits', 'label': _('Posted Equipment Credit Notes'), 'value': count('out_refund', 'posted'), 'icon': 'fa-undo'},
            ]}

    def action_open_billing_queue(self, key):
        self._require_billing_workspace()
        if key == 'pending':
            if not self.env.su and not self.env.user.has_group('equipment_operations_commercial.group_commercial'):
                raise AccessError(_('Commercial authorization is required.'))
            self.env['sale.order.line'].check_access('read')
            return self.env['ir.actions.act_window']._for_xml_id('equipment_operations_commercial.action_pending_billing') | {
                'domain': self._pending_billing_lines_domain()}
        if key not in ('draft', 'posted', 'credits'):
            raise ValidationError(_('Unknown billing workspace queue.'))
        return self._equipment_invoice_action('out_invoice') | {
            'name': _('Equipment Service Invoices'), 'domain': [('id', 'in', self._billing_invoice_ids()),
                ('move_type', '=', 'out_refund' if key == 'credits' else 'out_invoice'),
                ('state', '=', 'draft' if key == 'draft' else 'posted')]}

    @api.model
    def action_open_equipment_invoice_library(self):
        dashboard = self.create({'company_id': self.env.company.id})
        dashboard._require_billing_workspace()
        return self._equipment_invoice_action('out_invoice') | {
            'name': _('Equipment Service Invoices'),
            'domain': [('id', 'in', dashboard._billing_invoice_ids(include_period=False))],
        }

    @api.model
    def action_open_equipment_supplier_bills(self):
        dashboard = self.create({'company_id': self.env.company.id})
        dashboard._require_billing_workspace()
        self.env['account.move'].check_access('read')
        self.env['account.move.line'].check_access('read')
        domain = [('company_id', '=', self.env.company.id),
            ('move_id.move_type', 'in', ['in_invoice', 'in_refund']), '|',
            ('equipment_operation_equipment_id', '!=', False),
            ('equipment_maintenance_request_id.equipment_id', '!=', False)]
        sites = self.env.user.equipment_location_ids.ids
        if sites:
            domain += ['|', '&', ('equipment_operation_equipment_id', '!=', False),
                ('equipment_operation_equipment_id.operation_location_id', 'child_of', sites), '&',
                ('equipment_operation_equipment_id', '=', False),
                ('equipment_maintenance_request_id.equipment_id.operation_location_id', 'child_of', sites)]
        moves = [move.id for move, in self.env['account.move.line']._read_group(domain, ['move_id'], [])]
        return dashboard._equipment_invoice_action('in_invoice') | {
            'name': _('Equipment Supplier Bills'), 'domain': [('id', 'in', moves)],
        }

    def _equipment_invoice_action(self, move_type):
        action = self.env['ir.actions.act_window']._for_xml_id(
            'account.action_move_in_invoice_type' if move_type == 'in_invoice' else 'account.action_move_out_invoice_type')
        action.update({'views': [(self.env.ref('equipment_operations_commercial.view_equipment_invoice_list').id, 'list'), (False, 'form')],
                       'context': {'default_move_type': move_type, 'default_company_id': self.company_id.id or self.env.company.id, 'create': False}})
        return action
