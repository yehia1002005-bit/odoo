from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestConfiguredStatus(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.site = cls.env['equipment.operation.location'].create({'name': 'Status site', 'code': 'ST15'})
        cls.category = cls.env['maintenance.equipment.category'].create({'name': 'Status equipment'})
        cls.asset = cls.env['maintenance.equipment'].create({'name': 'Status asset', 'operation_enabled': True,
            'operation_code': 'ST15', 'operation_location_id': cls.site.id, 'category_id': cls.category.id})
        cls.blocked = cls.env['equipment.operation.status.policy'].create({'name': 'Waiting authorization',
            'code': 'BLOCK15', 'canonical_state': 'available', 'block_dispatch': True})
        cls.ready = cls.env['equipment.operation.status.policy'].create({'name': 'Authorized',
            'code': 'READY15', 'canonical_state': 'available'})
        cls.blocked.allowed_next_ids = [Command.link(cls.ready.id)]

    def test_transition_reason_and_history_protection(self):
        with self.assertRaises(ValidationError):
            self.asset.action_change_business_status(self.blocked.id, '')
        self.asset.action_change_business_status(self.blocked.id, 'Waiting for delivery')
        with self.assertRaises(AccessError):
            self.asset.write({'operation_status_id': self.ready.id})
        with self.assertRaises(UserError):
            self.blocked.write({'block_dispatch': False})
        self.assertTrue(self.asset.operation_dispatch_blocked)
        if 'equipment.operation.dashboard' in self.env:
            dashboard = self.env['equipment.operation.dashboard'].create({'equipment_id': self.asset.id})
            self.assertEqual(dashboard.available_count, 0)
            action = dashboard.action_open_available_equipment()
            self.assertNotIn(self.asset, self.env['maintenance.equipment'].search(action['domain']))
            other = dashboard.action_open_other_equipment()
            self.assertIn(self.asset, self.env['maintenance.equipment'].search(other['domain']))
        self.asset.action_change_business_status(self.ready.id, 'Delivery verified')
        with self.assertRaises(UserError):
            self.asset.action_change_business_status(self.blocked.id, 'Not an allowed transition')
        events = self.asset.operation_status_event_ids
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0].reason, 'Delivery verified')
        with self.assertRaises(AccessError):
            events.write({'reason': 'tampering'})
        with self.assertRaises(AccessError):
            events.unlink()

    def test_technical_changes_cannot_clear_business_dispatch_block(self):
        self.asset.action_change_business_status(self.blocked.id, 'Await fuel')
        self.asset.action_mark_broken()
        self.asset.action_mark_available()
        self.assertEqual(self.asset.operation_status_id, self.blocked)
        operation_type = self.env['equipment.operation.type'].create({'name': 'Handling', 'qualification_required': False})
        request = self.env['equipment.operation.request'].create({'location_id': self.site.id,
            'operation_type_id': operation_type.id, 'category_id': self.category.id,
            'purpose': 'Status reservation', 'planned_start': '2026-12-12 08:00:00',
            'planned_end': '2026-12-12 10:00:00', 'uom_id': self.env.ref('uom.product_uom_hour').id})
        request._workflow_write({'state': 'approved'})
        order = self.env['equipment.operation.order'].create({'request_id': request.id,
            'location_id': self.site.id, 'operation_type_id': operation_type.id,
            'planned_start': request.planned_start, 'planned_end': request.planned_end})
        self.assertNotIn(self.asset, order._filter_dispatch_candidates(self.asset))
        operator = self.env['res.users'].create({'name': 'Active driver', 'login': 'status-active-driver',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_operator').ids)]})
        with self.assertRaisesRegex(ValidationError, 'configured equipment status'), self.cr.savepoint():
            self.env['equipment.operation.assignment'].with_context(lang='en_US').create({'order_id': order.id,
                'equipment_id': self.asset.id, 'operator_id': operator.id,
                'planned_start': order.planned_start, 'planned_end': order.planned_end})

    def test_unauthorized_user_and_cross_company_status(self):
        operator = self.env['res.users'].create({'name': 'Policy operator', 'login': 'policy-operator',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_operator').ids)]})
        with self.assertRaises(AccessError):
            self.asset.with_user(operator).action_change_business_status(self.ready.id, 'Unauthorized')
        other = self.env['res.company'].create({'name': 'Other policy company'})
        foreign = self.env['equipment.operation.status.policy'].create({'name': 'Foreign', 'code': 'FOREIGN',
            'company_id': other.id, 'canonical_state': 'available'})
        with self.assertRaises(ValidationError):
            self.asset.action_change_business_status(foreign.id, 'Wrong company')

    def test_context_cannot_inject_status(self):
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['maintenance.equipment'].with_context(default_operation_status_id=self.ready.id).create({'name': 'Injected status'})
