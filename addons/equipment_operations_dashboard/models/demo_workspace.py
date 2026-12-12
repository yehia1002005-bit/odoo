from odoo import fields, models


class EquipmentDemoCapacity(models.Model):
    _inherit = 'equipment.operation.demo.workspace'

    def _populate_samples(self):
        records = super()._populate_samples()
        equipment = [record for record in records if record._name == 'maintenance.equipment']
        capacities = self.env['equipment.operation.capacity'].create([{
            'company_id': self.company_id.id, 'equipment_id': asset.id,
            'location_id': asset.operation_location_id.id, 'date': fields.Date.today(),
            'planned_hours': 8, 'available_hours': 8,
        } for asset in equipment])
        return records + list(capacities)

    def action_open_dashboard(self):
        self.ensure_one()
        self._require_demo_admin()
        # Reuse the active-company guard and scope the live dashboard to demo data.
        action = self._open_samples('equipment.operation.dashboard')
        action['params']['action'].update({'view_mode': 'form', 'domain': []})
        action['params']['action']['context'].update({'default_company_id': self.company_id.id,
                                  'default_date_from': fields.Date.today(),
                                  'default_date_to': fields.Date.today()})
        return action

    def _sample_action_ids(self):
        return dict(super()._sample_action_ids(), **{
            'equipment.operation.dashboard': 'equipment_operations_dashboard.action_dashboard',
        })
