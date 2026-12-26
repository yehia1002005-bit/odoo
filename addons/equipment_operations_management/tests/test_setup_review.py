from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from ..models.setup_review import _distinct_reviewers


@tagged('post_install', '-at_install')
class TestEquipmentSetupReview(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(su=True)
        cls.company = cls.env['res.company'].create({'name': 'Setup Review Company'})
        cls.scoped = cls.env(context=dict(cls.env.context, allowed_company_ids=cls.company.ids))
        cls.review = cls.scoped['equipment.operation.setup.review'].create({'company_id': cls.company.id})

    def _results(self):
        self.review.invalidate_recordset(['check_results', 'report_html'])
        return {line['key']: line for line in self.review.check_results}

    def test_empty_configuration_is_not_ready(self):
        self.assertFalse(self.scoped['equipment.operation.setup.review'].new({'company_id': False}).check_results)
        results = self._results()
        self.assertEqual(results['locations']['state'], 'attention')
        self.assertEqual(results['equipment']['state'], 'attention')
        self.assertEqual(results['independent_reviewers']['state'], 'unverified')
        self.assertEqual(results['enterprise_acceptance']['state'], 'review')
        self.assertEqual(results['staging_acceptance']['state'], 'review')

    def test_scope_refresh_and_no_business_writes(self):
        other = self.env['equipment.operation.location'].create({'name': 'Outside', 'code': 'OUT'})
        self.assertEqual(self._results()['locations']['count'], 0)
        location = self.scoped['equipment.operation.location'].create({'name': 'Actual Yard', 'code': 'ACT'})
        before = (location.write_date, other.write_date)
        self.assertEqual(self._results()['locations']['count'], 1)
        self.review.action_refresh()
        self.assertEqual(self._results()['location_responsible']['count'], 1)
        location.responsible_id = self.env.user
        self.assertEqual(self._results()['location_responsible']['count'], 0)
        self.assertEqual(other.write_date, before[1])
        self.assertEqual(self.scoped['equipment.operation.location'].search_count([('company_id', '=', self.company.id)]), 1)

    def test_requester_and_disallowed_company_cannot_review(self):
        requester = self.env['res.users'].create({'name': 'Review Requester', 'login': 'setup-review-requester',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_requester').ids)]})
        with self.assertRaises(AccessError):
            self.review.with_user(requester).action_refresh()
        restricted_admin = self.env['res.users'].create({'name': 'Scoped Setup Admin', 'login': 'setup-review-admin',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set((self.env.ref('base.group_system') |
                self.env.ref('equipment_operations_management.group_manager')).ids)]})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.scoped['equipment.operation.setup.review'].with_user(restricted_admin).create({'company_id': self.env.company.id})

    def test_distinct_roles_and_site_restrictions(self):
        site = self.scoped['equipment.operation.location'].create({'name': 'Review Yard', 'code': 'REV'})
        hidden = self.scoped['equipment.operation.location'].create({'name': 'Other Yard', 'code': 'HID'})
        self.scoped['equipment.operation.type'].create({'name': 'Review Operation'})
        group = self.env.ref('equipment_operations_management.group_manager')
        self.scoped['equipment.operation.approval.rule'].create([
            {'name': 'First', 'sequence': 10, 'group_id': group.id},
            {'name': 'Second', 'sequence': 20, 'group_id': group.id}])
        def user(name):
            return self.env['res.users'].create({'name': name, 'login': name,
                'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
                'equipment_location_ids': [Command.set(site.ids)], 'group_ids': [Command.set(group.ids)]})
        first = user('setup-first')
        self.assertEqual(self._results()['approval_roles']['count'], 0)
        self.assertEqual(self._results()['independent_reviewers']['count'], 2)
        second = user('setup-second')
        self.assertEqual(self._results()['independent_reviewers']['count'], 1)
        second.active = False
        self.assertEqual(self._results()['independent_reviewers']['count'], 2)
        self.assertTrue(first.active)
        self.assertTrue(hidden.active)

    def test_matching_does_not_greedily_consume_unique_approver(self):
        self.assertTrue(_distinct_reviewers([{1, 2}, {1}]))
        self.assertFalse(_distinct_reviewers([{1}, {1}]))
        self.assertFalse(_distinct_reviewers([{1, 2}, {1, 2}, {1, 2}]))
        self.assertFalse(_distinct_reviewers([{1}, set()]))

    def test_functional_roles_and_scoped_admin(self):
        ref = self.env.ref
        core = 'equipment_operations_management.'
        roles = ref(core + 'privilege_equipment_operations').group_ids
        expected = ['requester', 'operator', 'supervisor', 'services', 'internal_auditor', 'full_admin']
        visible = {ref(core + 'group_' + key).id for key in expected}
        finance = ref('equipment_operations_account.group_finance', raise_if_not_found=False)
        if finance:
            visible.add(finance.id)
        self.assertEqual(set(roles.ids), visible)
        full = ref(core + 'group_full_admin')
        self.assertFalse(roles - full.all_implied_ids)
        self.assertNotIn(ref('base.group_system'), full.all_implied_ids)
        for xmlid in ('group_policy_manager', 'group_manager', 'group_dispatcher',
                      'equipment_operations_fuel.group_warehouse_officer',
                      'equipment_operations_commercial.group_commercial',
                      'equipment_operations_inspection.group_safety',
                      'equipment_operations_inspection.group_maintenance'):
            capability = ref(xmlid if '.' in xmlid else core + xmlid, raise_if_not_found=False)
            if capability:
                self.assertIn(capability, full.all_implied_ids)
        admin = self.env['res.users'].create({
            'name': 'Equipment admin', 'login': 'eq-full-admin',
            'group_ids': [Command.set(full.ids)]})
        review = self.env['equipment.operation.setup.review'].with_user(admin).create({
            'company_id': self.env.company.id})
        self.assertTrue(review.check_results)
