from datetime import timedelta
from odoo import fields, Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestEquipmentCardEvidence(TransactionCase):
    def setUp(self):
        super().setUp()
        self.site = self.env['equipment.operation.location'].create({'name': 'Card yard', 'code': 'CARD16'})
        self.category = self.env['maintenance.equipment.category'].create({'name': 'Card machinery'})
        self.asset = self.env['maintenance.equipment'].create({'name': 'Card asset',
            'operation_enabled': True, 'operation_code': 'CARD16', 'operation_location_id': self.site.id,
            'category_id': self.category.id})

    def test_next_maintenance_uses_open_native_schedules(self):
        first = fields.Datetime.now() + timedelta(days=2)
        self.env['maintenance.request'].create({'name': 'Later service', 'equipment_id': self.asset.id,
            'schedule_date': first + timedelta(days=3)})
        job = self.env['maintenance.request'].create({'name': 'Next service', 'equipment_id': self.asset.id,
            'schedule_date': first})
        self.assertEqual(self.asset.operation_next_maintenance_at, first)
        job.archive = True
        self.assertEqual(self.asset.operation_next_maintenance_at, first + timedelta(days=3))

    def test_readiness_retains_business_hold(self):
        self.assertTrue(self.asset.operation_dispatch_ready)
        policy = self.env['equipment.operation.status.policy'].create({'name': 'Awaiting documents',
            'code': 'CARD16-HOLD', 'canonical_state': 'available', 'block_dispatch': True})
        self.asset.action_change_business_status(policy.id, 'Training hold evidence')
        self.assertFalse(self.asset.operation_dispatch_ready)
        self.asset.action_mark_broken()
        self.asset.action_mark_available()
        self.assertFalse(self.asset.operation_dispatch_ready)

    def test_report_menus_keep_financial_role_boundaries(self):
        requester = self.env['res.users'].create({'name': 'Card report requester', 'login': 'card-report-requester',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_requester').ids)]})
        visible = self.env['ir.ui.menu'].with_user(requester)._visible_menu_ids()
        self.assertIn(self.env.ref('equipment_operations_management.menu_reports_root').id, visible)
        finance = self.env.ref('equipment_operations_account.menu_finance_root', raise_if_not_found=False)
        if finance:
            self.assertNotIn(finance.id, visible)
