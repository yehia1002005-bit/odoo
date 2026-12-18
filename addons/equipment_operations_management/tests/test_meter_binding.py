from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from ..numbering import repair_legacy_placeholders


@tagged('post_install', '-at_install')
class TestMeterEquipmentBinding(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(su=True)
        cls.env.user.group_ids = [Command.link(cls.env.ref('equipment_operations_management.group_manager').id)]
        cls.location = cls.env['equipment.operation.location'].create({'name': 'Meter Yard', 'code': 'METER-BIND'})
        category = cls.env['maintenance.equipment.category'].create({'name': 'Binding Category'})
        cls.equipment = cls.env['maintenance.equipment'].create([
            {'name': 'Bound Asset ' + str(i), 'operation_code': 'BIND-' + str(i), 'operation_enabled': True,
             'operation_location_id': cls.location.id, 'category_id': category.id} for i in range(2)])
        cls.meters = cls.env['equipment.operation.meter'].create([
            {'name': 'Engine', 'equipment_id': equipment.id, 'uom_id': cls.env.ref('uom.product_uom_hour').id}
            for equipment in cls.equipment])
        cls.reading = cls.env['equipment.operation.meter.reading'].create({'meter_id': cls.meters[0].id, 'date': '2020-01-01 00:00:00', 'value': 10})
        cls.reviewer = cls.env['res.users'].create({'name': 'Independent Meter Reviewer', 'login': 'meter-independent-reviewer',
            'company_id': cls.env.company.id, 'company_ids': [Command.set(cls.env.company.ids)],
            'group_ids': [Command.set(cls.env.ref('equipment_operations_management.group_manager').ids)]})

    def test_meter_identity_and_reading_equipment_cannot_be_forged(self):
        self.assertEqual(self.reading.equipment_id, self.equipment[0])
        self.assertIn('BIND-0', self.meters[0].display_name)
        self.assertNotEqual(self.meters[0].display_name, self.meters[1].display_name)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['equipment.operation.meter.reading'].create({'meter_id': self.meters[0].id,
                'equipment_id': self.equipment[1].id, 'value': 10})
        # Even a meter without readings must never migrate to a different asset.
        with self.assertRaises(UserError):
            self.meters[1].write({'equipment_id': self.equipment[0].id})
        with self.assertRaises(AccessError):
            self.meters[1].write({'replaces_id': self.meters[0].id})
        self.assertEqual(self.meters[1].equipment_id, self.equipment[1])

    def test_correction_keeps_original_meter_equipment_and_reading(self):
        model = self.env['equipment.operation.meter.correction']
        values = {'reading_id': self.reading.id, 'corrected_value': 12, 'reason': 'Verified correction'}
        with self.assertRaises(ValidationError), self.cr.savepoint():
            model.create(dict(values, equipment_id=self.equipment[1].id))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            model.create(dict(values, meter_id=self.meters[1].id))
        correction = model.create(values)
        self.assertEqual(correction.equipment_id, self.equipment[0])
        correction.action_submit()
        correction.with_user(self.reviewer).action_approve()
        self.assertEqual(self.reading.value, 10)
        self.assertEqual(self.reading.effective_value, 12)
        with self.assertRaises(AccessError):
            correction.write({'equipment_id': self.equipment[1].id})

    def test_replacement_preserves_equipment_for_both_meters_and_readings(self):
        model = self.env['equipment.operation.meter.replacement']
        values = {'meter_id': self.meters[0].id, 'new_meter_name': 'Replacement Engine',
                  'closing_value': 12, 'initial_value': 0, 'reason': 'Meter replacement'}
        with self.assertRaises(ValidationError), self.cr.savepoint():
            model.create(dict(values, equipment_id=self.equipment[1].id))
        document = model.create(values)
        document.action_submit()
        document.with_user(self.reviewer).action_approve()
        self.assertEqual(document.equipment_id, self.equipment[0])
        self.assertEqual(document.new_meter_id.equipment_id, self.equipment[0])
        self.assertTrue(all(reading.equipment_id == self.equipment[0]
            for reading in (document.meter_id | document.new_meter_id).reading_ids))
        with self.assertRaises(AccessError):
            document.write({'equipment_id': self.equipment[1].id})

    def test_shared_fallback_preserves_company_sequence_and_is_repeat_safe(self):
        sequence = self.env['ir.sequence'].create({'name': 'Scoped Numbering',
            'code': 'equipment.operation.numbering.test', 'company_id': self.env.company.id,
            'prefix': 'SCOPE/', 'padding': 4, 'number_next': 7})
        self.env['ir.model.data'].create({'module': '__test__', 'name': 'scoped_numbering',
            'model': 'ir.sequence', 'res_id': sequence.id})
        self.assertEqual(sequence.next_by_id(), 'SCOPE/0007')
        next_value = sequence.number_next_actual
        setup = self.env['equipment.operation.document']
        setup._ensure_numbering_fallbacks(['__test__.scoped_numbering'])
        setup._ensure_numbering_fallbacks(['__test__.scoped_numbering'])
        fallback = self.env['ir.sequence'].search([('code', '=', sequence.code), ('company_id', '=', False)])
        self.assertEqual(len(fallback), 1)
        self.assertEqual(sequence.company_id, self.env.company)
        self.assertEqual(sequence.number_next_actual, next_value)
        other = self.env['res.company'].create({'name': 'Numbering Other Company'})
        self.assertEqual(fallback.with_company(other).next_by_code(sequence.code), 'SCOPE/0008')
        self.assertEqual(sequence.next_by_id(), 'SCOPE/0008')

    def test_legacy_placeholder_repair_preserves_state_and_has_one_audit_note(self):
        shift = self.env['equipment.operation.operator.shift'].create({
            'location_id': self.location.id, 'operator_id': self.reviewer.id,
            'start': '2027-02-01 08:00:00', 'end': '2027-02-01 10:00:00'})
        domain = [('model', '=', shift._name), ('res_id', '=', shift.id)]
        before = self.env['mail.message'].search_count(domain)
        self.cr.execute("UPDATE equipment_operation_operator_shift SET name = 'New' WHERE id = %s", [shift.id])
        counts = repair_legacy_placeholders(self.cr)
        shift.invalidate_recordset(['name', 'state'])
        self.assertEqual(counts['equipment.operation.operator.shift'], 1)
        self.assertNotEqual(shift.name, 'New')
        self.assertEqual(shift.state, 'draft')
        domain = [('model', '=', shift._name), ('res_id', '=', shift.id)]
        notes = self.env['mail.message'].search(domain)
        self.assertEqual(len(notes), before + 1)
        self.assertTrue(any(shift.name in (note.body or '') for note in notes))
        self.assertFalse(repair_legacy_placeholders(self.cr))
        self.assertEqual(self.env['mail.message'].search_count(domain), before + 1)

    def test_document_numbers_generated_and_missing_sequence_fails_closed(self):
        operation = self.env['equipment.operation.type'].create({'name': 'Reference Operation'})
        values = {'location_id': self.location.id, 'category_id': self.equipment[0].category_id.id,
            'operation_type_id': operation.id, 'purpose': 'Numbering acceptance',
            'planned_start': '2027-01-01 08:00:00', 'planned_end': '2027-01-01 10:00:00',
            'uom_id': self.env.ref('uom.product_uom_unit').id, 'name': 'MANUAL-NUMBER'}
        requests = self.env['equipment.operation.request'].create([values, values])
        self.assertTrue(all(request.name.startswith('EQR/') for request in requests))
        self.assertEqual(len(set(requests.mapped('name'))), 2)
        self.assertTrue(requests._fields['name'].readonly)
        self.assertEqual(requests._fields['name'].string, 'Request Number')
        with self.assertRaises(AccessError):
            requests[0].write({'name': 'MANUAL-RENAME'})
        with patch.object(type(self.env['ir.sequence']), 'next_by_code', return_value=False):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.env['equipment.operation.request'].create(values)
