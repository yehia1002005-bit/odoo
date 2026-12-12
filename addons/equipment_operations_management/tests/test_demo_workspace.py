from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestDemoWorkspace(TransactionCase):
    def generate(self):
        action = self.env['equipment.operation.demo.workspace'].action_create_workspace()
        return self.env['equipment.operation.demo.workspace'].browse(action['res_id'])

    def test_idempotent_generation_is_company_isolated(self):
        original = self.env.company
        workspace = self.generate()
        again = self.generate()
        self.assertEqual(workspace, again)
        self.assertNotEqual(workspace.company_id, original)
        self.assertEqual(self.env.company, original)
        self.assertEqual(workspace.equipment_count, 6)
        self.assertEqual(workspace.request_count, 4)
        for model, ids in workspace.record_map.items():
            records = self.env[model].browse(ids)
            self.assertTrue(records.exists())
            self.assertEqual(records.mapped('company_id'), workspace.company_id)
        self.assertNotIn(workspace.company_id, original.child_ids)

    def test_archive_restore_retains_training_history(self):
        workspace = self.generate()
        request = self.env['equipment.operation.request'].browse(workspace.record_map['equipment.operation.request'][0])
        request.note = 'User training note retained on restore'
        workspace.with_company(workspace.company_id).action_archive_workspace()
        self.assertFalse(workspace.company_id.active)
        self.assertTrue(workspace.source_company_id.active)
        self.assertTrue(request.exists())
        with self.assertRaises(UserError):
            workspace.action_open_requests()
        self.assertEqual(self.generate(), workspace)
        self.assertFalse(workspace.company_id.active)
        workspace.action_restore_workspace()
        self.assertTrue(workspace.company_id.active)
        self.assertEqual(request.note, 'User training note retained on restore')
        self.assertEqual(workspace.action_open_requests()['params']['action']['context']['allowed_company_ids'], workspace.company_id.ids)

    def test_operator_and_non_system_manager_cannot_generate(self):
        manager = self.env['res.users'].create({
            'name': 'Demo manager without system access', 'login': 'demo-non-system-manager',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_manager').ids)],
        })
        with self.assertRaises(AccessError):
            self.env['equipment.operation.demo.workspace'].with_user(manager).action_create_workspace()
        system = self.env['res.users'].create({
            'name': 'System user without equipment approval role', 'login': 'demo-system-without-manager',
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)],
        })
        with self.assertRaises(AccessError):
            self.env['equipment.operation.demo.workspace'].with_user(system).action_create_workspace()

    def test_identity_and_owner_are_protected(self):
        workspace = self.generate()
        with self.assertRaises(AccessError):
            workspace.write({'company_id': workspace.source_company_id.id})
        with self.assertRaises(AccessError):
            self.env['equipment.operation.demo.workspace'].create({
                'name': 'Forged workspace', 'company_id': self.env.company.id,
                'source_company_id': self.env.company.id, 'owner_id': self.env.uid})
        with self.assertRaises(UserError):
            workspace.unlink()
        other = self.env['res.users'].create({
            'name': 'Other demo admin', 'login': 'other-demo-admin',
            'group_ids': [Command.set((self.env.ref('base.group_system') |
                                      self.env.ref('equipment_operations_management.group_manager')).ids)],
        })
        with self.assertRaises(AccessError):
            workspace.with_user(other).action_archive_workspace()

    def test_generated_documents_are_drafts_not_fake_approvals(self):
        workspace = self.generate()
        for model, ids in workspace.record_map.items():
            records = self.env[model].browse(ids)
            if 'state' in records._fields:
                self.assertEqual(set(records.mapped('state')), {'draft'})
        for model in ('account.move', 'stock.picking', 'sale.order', 'purchase.order'):
            if model in self.env:
                self.assertFalse(self.env[model].search_count([('company_id', '=', workspace.company_id.id)]))
        self.assertNotIn('equipment.operation.log', workspace.record_map)
        self.assertNotIn('res.users', workspace.record_map)

    def test_failed_generation_rolls_back_the_whole_workspace(self):
        Model = self.env['equipment.operation.demo.workspace']
        before_companies = self.env['res.company'].with_context(active_test=False).search([])
        with self.assertRaises(UserError), self.cr.savepoint():
            with patch.object(type(Model), '_populate_samples', side_effect=UserError('Demo provider failed')):
                Model.action_create_workspace()
        self.assertFalse(Model.search([('owner_id', '=', self.env.uid)]))
        self.assertEqual(self.env['res.company'].with_context(active_test=False).search([]), before_companies)

    def test_regular_authorized_admin_can_generate_without_sudo(self):
        admin = self.env['res.users'].create({
            'name': 'Authorized demo administrator', 'login': 'authorized-demo-admin',
            'group_ids': [Command.set((self.env.ref('base.group_system') |
                                      self.env.ref('equipment_operations_management.group_manager')).ids)],
        })
        Model = self.env['equipment.operation.demo.workspace'].with_user(admin)
        self.assertFalse(Model.env.su)
        action = Model.action_create_workspace()
        workspace = Model.browse(action['res_id'])
        self.assertEqual(workspace.owner_id, admin)
        self.assertEqual(workspace.equipment_count, 6)
        self.assertIn(workspace.company_id, admin.company_ids)
        workspace.action_archive_workspace()
        workspace.action_restore_workspace()
