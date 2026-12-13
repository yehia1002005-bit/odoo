from odoo import api, fields, models


class EquipmentCardUtilization(models.Model):
    _inherit = 'maintenance.equipment'

    operation_month_utilization = fields.Float(compute='_compute_operation_month_utilization',
        digits=(16, 2), groups='equipment_operations_management.group_requester', string='Month-to-date Utilization (%)')
    operation_month_utilization_defined = fields.Boolean(compute='_compute_operation_month_utilization', groups='equipment_operations_management.group_requester')
    operation_capacity_ids = fields.One2many('equipment.operation.capacity', 'equipment_id', groups='equipment_operations_management.group_requester')

    @api.depends_context('tz', 'uid', 'allowed_company_ids')
    @api.depends('operation_capacity_ids.state', 'operation_capacity_ids.available_hours',
                 'operation_capacity_ids.date', 'operation_card_log_ids.state',
                 'operation_card_log_ids.operating_hours', 'operation_card_log_ids.date', 'active', 'operation_enabled')
    def _compute_operation_month_utilization(self):
        full_log_scope = self.env.su or any(
            self.env.ref(group, raise_if_not_found=False) and self.env.user.has_group(group)
            for group in ('equipment_operations_management.group_supervisor',
                          'equipment_operations_management.group_auditor',
                          'equipment_operations_commercial.group_commercial'))
        today = fields.Date.context_today(self)
        first = today.replace(day=1)
        domain = [('equipment_id', 'in', self.ids), ('company_id', 'in', self.company_id.ids),
                  ('date', '>=', first), ('date', '<=', today), ('state', '=', 'approved')]
        capacities = {equipment.id: (hours or 0, count) for equipment, hours, count in
            self.env['equipment.operation.capacity']._read_group(domain, ['equipment_id'], ['available_hours:sum', '__count'])}
        hours = {equipment.id: value or 0 for equipment, value in
            self.env['equipment.operation.log']._read_group(domain, ['equipment_id'], ['operating_hours:sum'])}
        for equipment in self:
            available, count = capacities.get(equipment.id, (0, 0))
            defined = bool(full_log_scope and equipment.active and equipment.operation_enabled and count == today.day and available > 0)
            equipment.operation_month_utilization_defined = defined
            equipment.operation_month_utilization = hours.get(equipment.id, 0) / available * 100 if defined else 0
