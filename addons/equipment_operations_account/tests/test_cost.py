from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.equipment_operations_management.tests.test_foundation import (
    TestEquipmentFoundation,
)


@tagged("post_install", "-at_install")
class TestEquipmentCost(TestEquipmentFoundation, AccountTestInvoicingCommon):
    def _expense(self):
        move = self.env["account.move"].create(
            {
                "journal_id": self.company_data["default_journal_misc"].id,
                "line_ids": [
                    Command.create(
                        {
                            "name": "Rental Expense",
                            "account_id": self.company_data[
                                "default_account_expense"
                            ].id,
                            "debit": 100,
                        }
                    ),
                    Command.create(
                        {
                            "name": "Counterpart",
                            "account_id": self.company_data[
                                "default_account_assets"
                            ].id,
                            "credit": 100,
                        }
                    ),
                ],
            }
        )
        return move, move.line_ids.filtered(lambda line: line.debit)

    def _cost(self, source, ratio=1, equipment=None):
        return self.env["equipment.operation.cost"].create(
            {
                "equipment_id": (equipment or self.equipment).id,
                "location_id": self.location.id,
                "basis": "actual",
                "source_line_id": source.id,
                "allocation_ratio": ratio,
            }
        )

    def test_posted_source_allocation_and_no_duplicate_journals(self):
        move, source = self._expense()
        cost = self._cost(source, 0.6)
        with self.assertRaises(UserError):
            cost.action_approve()
        move.action_post()
        count = self.env["account.move"].search_count([])
        cost.action_approve()
        self.assertEqual(cost.actual_amount, 60)
        dashboard = self.env['equipment.operation.dashboard'].create({'company_id': self.company.id,
            'equipment_id': self.equipment.id, 'date_from': source.date, 'date_to': source.date})
        self.assertEqual(dashboard.finance_workspace['cost_rows'][0]['amount'], 60)
        self.assertEqual(dashboard.finance_workspace['cost_rows'][0]['share'], 100)
        action = dashboard.action_open_cost_kind(cost.kind)
        self.assertIn(cost, self.env[action['res_model']].search(action['domain']))
        self.assertEqual(self.env["account.move"].search_count([]), count)
        other = self.equipment.copy(
            {"operation_code": "COST-OTHER", "serial_no": False}
        )
        excessive = self._cost(source, 0.5, other)
        with self.assertRaises(ValidationError):
            excessive.action_approve()
        with self.assertRaises(UserError):
            cost.estimated_amount = 5
        cost.reversal_reason = "Correct allocation key after review"
        cost.action_reverse()
        self.assertEqual(cost.state, "reversed")
        excessive.action_approve()
        self.assertEqual(excessive.actual_amount, 50)

    def test_financial_data_is_not_available_to_operators(self):
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.env["equipment.operation.cost"].with_user(self.requester).search([])
        with self.assertRaises(AccessError):
            self.equipment.with_user(self.requester).action_open_costs()

    def test_cost_form_analytic_lookup_is_read_only_and_company_scoped(self):
        plan = self.env['account.analytic.plan'].create({'name': 'Equipment Allocation Plan'})
        account = self.env['account.analytic.account'].create({
            'name': 'Equipment Cost Centre', 'plan_id': plan.id, 'company_id': self.company.id})
        other_company = self.env['res.company'].create({'name': 'Other Analytic Company'})
        foreign = self.env['account.analytic.account'].create({
            'name': 'Other Cost Centre', 'plan_id': plan.id, 'company_id': other_company.id})
        for role in ('equipment_operations_account.group_finance',
                     'equipment_operations_management.group_internal_auditor'):
            user = self.env['res.users'].create({
                'name': role, 'login': role + '-analytic-form',
                'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
                'group_ids': [Command.set(self.env.ref(role).ids)]})
            scoped = self.env(user=user, su=False, context=dict(
                self.env.context, allowed_company_ids=self.company.ids))
            plans = scoped['account.analytic.plan'].get_relevant_plans(company_id=self.company.id)
            self.assertIn(plan.id, [row['id'] for row in plans])
            self.assertEqual(scoped['account.analytic.account'].browse(account.id).read(['name'])[0]['name'], account.name)
            with self.assertRaises(AccessError):
                scoped['account.analytic.account'].browse(foreign.id).read(['name'])
            for model in ('account.analytic.plan', 'account.analytic.account', 'account.analytic.applicability'):
                self.assertTrue(scoped[model].has_access('read'))
                for operation in ('create', 'write', 'unlink'):
                    self.assertFalse(scoped[model].has_access(operation))
