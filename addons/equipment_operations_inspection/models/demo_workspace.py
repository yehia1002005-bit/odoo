from odoo import fields, models, _
from datetime import timedelta


class EquipmentDemoInspection(models.Model):
    _inherit = 'equipment.operation.demo.workspace'

    def _populate_samples(self):
        records = super()._populate_samples()
        equipment = next(r for r in records if r._name == 'maintenance.equipment')
        supplier = self.env['res.partner'].create({
            'name': _('DEMO Equipment Supplier'), 'company_id': self.company_id.id,
        })
        template = self.env['equipment.operation.inspection.template'].create({
            'name': _('DEMO Pre-operation Checklist'), 'company_id': self.company_id.id,
            'category_id': equipment.category_id.id,
            'line_ids': [(0, 0, {'name': _('Brakes and emergency stop'), 'critical': True}),
                         (0, 0, {'name': _('Oil and coolant levels')})],
        })
        inspection = self.env['equipment.operation.inspection'].create({
            'company_id': self.company_id.id, 'equipment_id': equipment.id,
            'location_id': equipment.operation_location_id.id, 'template_id': template.id,
        })
        agreement = self.env['equipment.operation.service.agreement'].create({
            'company_id': self.company_id.id, 'equipment_id': equipment.id,
            'location_id': equipment.operation_location_id.id, 'supplier_id': supplier.id,
            'contract_reference': 'DEMO-WARRANTY-001', 'kind': 'warranty',
            'date_start': fields.Date.today(), 'date_end': fields.Date.today() + timedelta(days=365),
            'terms': _('DEMO Training Agreement. No supplier liability or financial posting.'),
        })
        return records + [supplier, template, inspection, agreement]

    def action_open_inspections(self):
        return self._open_samples('equipment.operation.inspection')

    def action_open_agreements(self):
        return self._open_samples('equipment.operation.service.agreement')

    def _sample_action_ids(self):
        return dict(super()._sample_action_ids(), **{
            'equipment.operation.inspection': 'equipment_operations_inspection.action_inspections',
            'equipment.operation.service.agreement': 'equipment_operations_inspection.action_service_agreements',
        })
