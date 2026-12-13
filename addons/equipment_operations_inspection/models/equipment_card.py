from odoo import api, fields, models


class EquipmentSafetyCard(models.Model):
    _inherit = 'maintenance.equipment'

    operation_safety_blocked = fields.Boolean(compute='_compute_operation_safety_card', string='Critical Safety Hold')
    operation_meter_maintenance_due = fields.Boolean(compute='_compute_operation_safety_card', string='Meter Maintenance Due')
    operation_maintenance_plan_ids = fields.One2many('equipment.operation.maintenance.plan', 'equipment_id')

    @api.depends('inspection_ids.critical_failure', 'inspection_ids.state',
                 'operation_maintenance_plan_ids.active', 'operation_maintenance_plan_ids.block_when_due',
                 'operation_maintenance_plan_ids.next_due_value',
                 'operation_maintenance_plan_ids.meter_id.reading_ids.value')
    def _compute_operation_safety_card(self):
        # Existence/threshold-only safety summaries for equipment already readable
        # by the caller. Never expose hidden inspection or employee details.
        critical = {equipment.id for equipment, in self.env['equipment.operation.inspection'].sudo()._read_group([
            ('equipment_id', 'in', self.ids), ('critical_failure', '=', True), ('state', '!=', 'resolved')], ['equipment_id'], [])}
        plans = self.env['equipment.operation.maintenance.plan'].sudo().search([
            ('equipment_id', 'in', self.ids), ('active', '=', True), ('block_when_due', '=', True)])
        due = set(plans.filtered(lambda plan: plan.meter_id.current_value >= plan.next_due_value).equipment_id.ids)
        for equipment in self:
            equipment.operation_safety_blocked = equipment.id in critical
            equipment.operation_meter_maintenance_due = equipment.id in due

    @api.depends('active', 'operation_enabled', 'operation_state', 'operation_dispatch_blocked',
                 'operation_safety_blocked', 'operation_meter_maintenance_due')
    def _compute_operation_dispatch_ready(self):
        super()._compute_operation_dispatch_ready()
        for equipment in self:
            equipment.operation_dispatch_ready = equipment.operation_dispatch_ready and not (
                equipment.operation_safety_blocked or equipment.operation_meter_maintenance_due)

    @api.model
    def _available_for_dispatch_domain(self, domain):
        domain = super()._available_for_dispatch_domain(domain)
        visible = self.search(domain)
        eligible = visible.filtered('operation_dispatch_ready')
        return domain + [('id', 'in', eligible.ids)]
