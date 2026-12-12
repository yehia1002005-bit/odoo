from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestReceivingInspection(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.source = cls.env['equipment.operation.location'].create({'name': 'Source yard', 'code': 'RC15-S'})
        cls.destination = cls.env['equipment.operation.location'].create({'name': 'Destination yard', 'code': 'RC15-D'})
        cls.category = cls.env['maintenance.equipment.category'].create({'name': 'Receipt category', 'receiving_inspection_required': True})
        cls.equipment = cls.env['maintenance.equipment'].create({'name': 'Transferred asset', 'operation_enabled': True,
            'operation_code': 'RC15', 'operation_location_id': cls.source.id, 'category_id': cls.category.id})
        cls.receiver = cls.env['res.users'].create({'name': 'Receipt manager', 'login': 'receipt-manager15',
            'group_ids': [Command.set(cls.env.ref('equipment_operations_management.group_manager').ids)]})
        cls.template = cls.env['equipment.operation.inspection.template'].create({'name': 'Receiving checks',
            'category_id': cls.category.id, 'line_ids': [Command.create({'name': 'Brakes', 'critical': True})]})

    def transfer(self):
        return self.env['equipment.operation.transfer'].create({'equipment_id': self.equipment.id,
            'location_id': self.source.id, 'destination_id': self.destination.id})

    def test_arrival_inspection_independence_and_policy_snapshot(self):
        transfer = self.transfer()
        transfer.action_dispatch()
        event = self.equipment.operation_status_event_ids[0]
        self.assertEqual((event.source_model, event.source_id), (transfer._name, transfer.id))
        self.category.receiving_inspection_required = False
        self.assertTrue(transfer.requires_receipt_inspection)
        with self.assertRaises(UserError):
            transfer.action_arrive()
        with self.assertRaises(UserError):
            transfer.with_user(self.receiver).action_receive()
        transfer.with_user(self.receiver).action_arrive()
        self.assertEqual(self.equipment.operation_location_id, self.destination)
        self.assertEqual(self.equipment.operation_state, 'out_of_service')
        inspection = self.env['equipment.operation.inspection'].with_user(self.receiver).create({
            'equipment_id': self.equipment.id, 'location_id': self.destination.id,
            'template_id': self.template.id, 'kind': 'handover', 'receiving_transfer_id': transfer.id})
        transfer.with_user(self.receiver).write({'receipt_inspection_id': inspection.id})
        with self.assertRaises(UserError):
            transfer.with_user(self.receiver).action_receive()
        with self.assertRaises(AccessError):
            inspection.write({'receiving_transfer_id': False})
        inspection.line_ids.result = 'pass'
        inspection.action_submit()
        inspection.with_user(self.env.user).action_approve()
        transfer.with_user(self.receiver).action_receive()
        self.assertEqual(transfer.state, 'received')
        self.assertEqual(self.equipment.operation_state, 'available')
        with self.assertRaises(UserError):
            transfer.with_user(self.receiver).write({'receipt_inspection_id': False})

    def test_arrived_equipment_remains_excluded_until_receipt(self):
        transfer = self.transfer()
        transfer.action_dispatch()
        transfer.with_user(self.receiver).action_arrive()
        # Even a later safety release of the technical state cannot complete handover.
        self.equipment._set_operation_state('available')
        self.assertTrue(self.equipment.operation_dispatch_blocked)
        dashboard = self.env['equipment.operation.dashboard'].create({'equipment_id': self.equipment.id})
        self.assertEqual(dashboard.available_count, 0)
        action = dashboard.action_open_available_equipment()
        self.assertNotIn(self.equipment, self.env['maintenance.equipment'].search(action['domain']))
        operation_type = self.env['equipment.operation.type'].create({'name': 'Receipt activity', 'qualification_required': False})
        request = self.env['equipment.operation.request'].create({'location_id': self.destination.id,
            'operation_type_id': operation_type.id, 'category_id': self.category.id, 'purpose': 'Await receipt',
            'planned_start': '2026-12-12 08:00:00', 'planned_end': '2026-12-12 10:00:00',
            'uom_id': self.env.ref('uom.product_uom_hour').id})
        request._workflow_write({'state': 'approved'})
        order = self.env['equipment.operation.order'].create({'request_id': request.id,
            'location_id': self.destination.id, 'operation_type_id': operation_type.id,
            'planned_start': request.planned_start, 'planned_end': request.planned_end})
        self.assertNotIn(self.equipment, order._filter_dispatch_candidates(self.equipment))
        driver = self.env['res.users'].create({'name': 'Receiving driver', 'login': 'receiving-driver15',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_operator').ids)]})
        with self.assertRaisesRegex(ValidationError, 'awaiting receiving inspection'), self.cr.savepoint():
            self.env['equipment.operation.assignment'].with_context(lang='en_US').create({'order_id': order.id,
                'equipment_id': self.equipment.id, 'operator_id': driver.id,
                'planned_start': order.planned_start, 'planned_end': order.planned_end})
        with self.assertRaises(AccessError):
            transfer.write({'requires_receipt_inspection': False})

    def test_pending_receipt_blocks_a_second_transfer_after_technical_release(self):
        first = self.transfer()
        first.action_dispatch()
        first.with_user(self.receiver).action_arrive()
        self.equipment._set_operation_state('available')
        second = self.env['equipment.operation.transfer'].create({
            'equipment_id': self.equipment.id, 'location_id': self.destination.id,
            'destination_id': self.source.id})
        with self.assertRaisesRegex(UserError, 'pending equipment receipt'), self.cr.savepoint():
            second.with_context(lang='en_US').action_dispatch()
        self.assertEqual(second.state, 'draft')
        self.assertEqual(first.state, 'arrived')
        self.assertEqual(self.equipment.operation_location_id, self.destination)
