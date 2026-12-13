from odoo import api, fields, models


class EquipmentCard(models.Model):
    _inherit = 'maintenance.equipment'

    operation_card_log_ids = fields.One2many('equipment.operation.log', 'equipment_id')
    operation_next_maintenance_at = fields.Datetime(
        compute='_compute_operation_maintenance_schedule', string='Next Scheduled Maintenance')
    operation_dispatch_ready = fields.Boolean(
        compute='_compute_operation_dispatch_ready', string='Current Technical Readiness',
        help='Current equipment condition only. Scheduling still validates reservations, qualifications and the requested time interval.')

    @api.depends_context('uid', 'allowed_company_ids')
    @api.depends('maintenance_ids.schedule_date', 'maintenance_ids.archive', 'maintenance_ids.stage_id.done')
    def _compute_operation_maintenance_schedule(self):
        rows = self.env['maintenance.request']._read_group([
            ('equipment_id', 'in', self.ids), ('company_id', 'in', self.company_id.ids),
            ('archive', '=', False), ('stage_id.done', '=', False), ('schedule_date', '!=', False),
        ], ['equipment_id'], ['schedule_date:min'])
        dates = {equipment.id: scheduled for equipment, scheduled in rows}
        for equipment in self:
            equipment.operation_next_maintenance_at = dates.get(equipment.id)

    @api.depends('active', 'operation_enabled', 'operation_state', 'operation_dispatch_blocked')
    def _compute_operation_dispatch_ready(self):
        for equipment in self:
            equipment.operation_dispatch_ready = bool(equipment.active and equipment.operation_enabled
                and equipment.operation_state == 'available' and not equipment.operation_dispatch_blocked)
