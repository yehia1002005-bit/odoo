from datetime import datetime, time, timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class FuelWorkspace(models.TransientModel):
    _inherit = 'equipment.operation.dashboard'

    fuel_workspace = fields.Json(compute='_compute_fuel_workspace')

    def _fuel_request_scope(self):
        self.ensure_one()
        domain = [('company_id', '=', self.company_id.id)]
        if self.location_id:
            domain.append(('location_id', 'child_of', self.location_id.id))
        if self.equipment_id:
            domain.append(('equipment_id', '=', self.equipment_id.id))
        domain.extend(('order_id.request_id.' + key, op, value) for key, op, value in self._request_filters())
        return domain

    def _fuel_measurement_scope(self):
        return [('state', '=', 'approved')] + [
            ('operation_log_id.' + key, op, value) for key, op, value in self._log_period_domain()]

    def _fuel_move_scope(self, include_period=True):
        # Preserve authorization to the root request, not only stock-move access.
        domain = [('equipment_fuel_root_request_id', 'any', self._fuel_request_scope()), ('state', '=', 'done')]
        if include_period:
            domain += [('date', '>=', datetime.combine(self.date_from, time.min)),
                       ('date', '<', datetime.combine(self.date_to + timedelta(days=1), time.min))]
        return domain

    @api.depends('company_id', 'location_id', 'equipment_id', 'date_from', 'date_to', 'operator_id', 'customer_id', 'perspective')
    def _compute_fuel_workspace(self):
        for dashboard in self:
            if dashboard.perspective != 'fuel':
                dashboard.fuel_workspace = False
                continue
            request_scope = not bool(dashboard.operator_id)
            stock_access = self.env['stock.move'].has_access('read')
            request_domain = dashboard._fuel_request_scope()
            measured = dashboard._fuel_measurement_scope()
            issued = None
            issue_rows = {}
            if stock_access and request_scope:
                move_domain = dashboard._fuel_move_scope()
                issued = self.env['stock.move'].search_count(move_domain + [('equipment_fuel_direction', '=', 1)])
                for product, unit, direction, quantity in self.env['stock.move']._read_group(
                        move_domain, ['product_id', 'product_uom', 'equipment_fuel_direction'], ['quantity:sum']):
                    if direction not in (1, -1):
                        continue
                    key = f'{product.id}:{unit.id}'
                    row = issue_rows.setdefault(key, {'key': key, 'product': product.display_name,
                        'unit': unit.display_name, 'issued': 0, 'returned': 0})
                    row['issued' if direction == 1 else 'returned'] += quantity or 0
                for row in issue_rows.values():
                    row['net'] = row['issued'] - row['returned']
            dashboard.fuel_workspace = {
                'request_scope_defined': request_scope, 'stock_access': stock_access,
                'uncomparable_measurements': self.env['equipment.operation.fuel.log'].search_count(measured + [('variance_defined', '=', False)]),
                'cards': [
                    {'key': 'submitted', 'label': _('Awaiting Fuel Approval'), 'value': self.env['equipment.operation.fuel.request'].search_count(request_domain + [('state', '=', 'submitted')]) if request_scope else None, 'icon': 'fa-clock-o'},
                    {'key': 'approved', 'label': _('Approved Fuel Awaiting Issue'), 'value': self.env['equipment.operation.fuel.request'].search_count(request_domain + [('state', '=', 'approved')]) if request_scope else None, 'icon': 'fa-tint'},
                    {'key': 'issues', 'label': _('Completed Fuel Issue Operations'), 'value': issued, 'icon': 'fa-exchange'},
                    {'key': 'variance', 'label': _('Abnormal Measured Consumption'), 'value': self.env['equipment.operation.fuel.log'].search_count(measured + [('excess_consumption', '=', True)]), 'icon': 'fa-exclamation-triangle'},
                ], 'issue_rows': list(issue_rows.values()),
            }

    def action_open_fuel_queue(self, key):
        self.ensure_one()
        self.check_access('read')
        if key in ('submitted', 'approved', 'issues') and self.operator_id:
            raise UserError(_('Remove the operator filter to review fuel requests and stock issues.'))
        if key in ('submitted', 'approved'):
            model = 'equipment.operation.fuel.request'
            domain = self._fuel_request_scope() + [('state', '=', key)]
        elif key == 'issues':
            model = 'stock.move'
            self.env[model].check_access('read')
            domain = self._fuel_move_scope() + [('equipment_fuel_direction', '=', 1)]
        elif key == 'variance':
            model = 'equipment.operation.fuel.log'
            domain = self._fuel_measurement_scope() + [('excess_consumption', '=', True)]
        else:
            raise ValidationError(_('Unknown fuel workspace queue.'))
        self.env[model].check_access('read')
        return {'type': 'ir.actions.act_window', 'name': _('Fuel and Energy Source Records'),
                'res_model': model, 'view_mode': 'list,form', 'domain': domain}

    @api.model
    def action_open_fuel_issue_library(self):
        dashboard = self.create({'company_id': self.env.company.id})
        self.env['stock.move'].check_access('read')
        return {'type': 'ir.actions.act_window', 'name': _('Fuel Issue Operations'),
                'res_model': 'stock.move', 'view_mode': 'list,form',
                'domain': [term for term in dashboard._fuel_move_scope(include_period=False) if term[0] != 'state']}
