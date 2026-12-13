from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class FinanceWorkspace(models.TransientModel):
    _inherit = 'equipment.operation.dashboard'

    finance_workspace = fields.Json(compute='_compute_finance_workspace',
        groups='equipment_operations_account.group_finance_viewer')

    @api.depends('company_id', 'location_id', 'equipment_id', 'date_from', 'date_to',
                 'perspective', 'activity_scope_filtered', 'posted_external_revenue', 'allocated_posted_cost',
                 'allocated_result', 'allocated_margin', 'margin_defined', 'cost_per_hour_defined', 'cost_per_operating_hour')
    def _compute_finance_workspace(self):
        for dashboard in self:
            if dashboard.perspective not in ('executive', 'finance', 'cost', 'commercial'):
                dashboard.finance_workspace = False
                continue
            defined = not dashboard._has_activity_filter()
            cost_rows = []
            if defined:
                labels = dict(self.env['equipment.operation.cost']._fields['kind']._description_selection(self.env))
                for kind, amount in self.env['equipment.operation.cost']._read_group(
                        dashboard._cost_domain(), ['kind'], ['actual_amount:sum']):
                    cost_rows.append({'key': kind, 'label': labels.get(kind, kind), 'amount': amount or 0})
                total = sum(row['amount'] for row in cost_rows)
                comparable = total > 0 and all(row['amount'] >= 0 for row in cost_rows)
                for row in cost_rows:
                    row['share'] = row['amount'] / total * 100 if comparable else None
            dashboard.finance_workspace = {'scope_defined': defined, 'cost_rows': cost_rows,
                'currency': dashboard.company_id.currency_id.name,
                'digits': dashboard.company_id.currency_id.decimal_places,
                'cards': [
                    {'key': 'revenue', 'label': _('Posted External Service Revenue'), 'value': dashboard.posted_external_revenue if defined else None, 'action': 'action_open_posted_revenue', 'icon': 'fa-line-chart'},
                    {'key': 'cost', 'label': _('Allocated Posted Operating Costs'), 'value': dashboard.allocated_posted_cost if defined else None, 'action': 'action_open_posted_costs', 'icon': 'fa-calculator'},
                    {'key': 'result', 'label': _('Result After Posted Cost Allocation'), 'value': dashboard.allocated_result if defined else None, 'action': 'action_open_financial_review', 'icon': 'fa-balance-scale'},
                    {'key': 'margin', 'label': _('Allocated Margin (%)'), 'value': dashboard.allocated_margin if defined and dashboard.margin_defined else None, 'action': 'action_open_financial_review', 'icon': 'fa-percent', 'percent': True},
                ],
                'cost_per_hour': dashboard.cost_per_operating_hour if defined and dashboard.cost_per_hour_defined else None,
            }

    def _require_finance_workspace(self):
        self.ensure_one()
        self.check_access('read')
        if not self.env.su and not self.env.user.has_group('equipment_operations_account.group_finance_viewer'):
            raise AccessError(_('Equipment financial viewing rights are required.'))
        if self._has_activity_filter():
            raise UserError(_('Clear activity filters before reviewing equipment-level financial totals.'))

    def action_open_posted_revenue(self):
        self._require_finance_workspace()
        self.env['account.move.line'].check_access('read')
        return {'type': 'ir.actions.act_window', 'name': _('Posted Equipment Service Revenue Sources'),
                'res_model': 'account.move.line', 'view_mode': 'list,form', 'domain': self._revenue_domain()}

    def action_open_financial_review(self):
        self._require_finance_workspace()
        return {'type': 'ir.actions.act_window', 'name': _('Financial Source Review'),
                'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new',
                'views': [(self.env.ref('equipment_operations_account.view_financial_source_review').id, 'form')]}

    @api.model
    def action_open_equipment_revenue_library(self):
        dashboard = self.create({'company_id': self.env.company.id})
        action = dashboard.action_open_posted_revenue()
        action['domain'] = [term for term in action['domain'] if term[0] != 'date']
        return action

    def action_open_cost_kind(self, kind):
        self._require_finance_workspace()
        model = self.env['equipment.operation.cost']
        model.check_access('read')
        if kind not in dict(model._fields['kind']._description_selection(self.env)):
            raise ValidationError(_('Unknown operating cost classification.'))
        return {'type': 'ir.actions.act_window', 'name': _('Posted Cost Classification Sources'),
                'res_model': model._name, 'view_mode': 'list,form,pivot',
                'domain': self._cost_domain() + [('kind', '=', kind)]}
