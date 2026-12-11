from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from .test_commercial import TestEquipmentCommercial


@tagged("post_install", "-at_install")
class TestEquipmentFinance(TestEquipmentCommercial):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.finance_reviewer = cls.env["res.users"].create(
            {
                "name": "Independent Financial Reviewer",
                "login": "eq-financial-reviewer",
                "company_id": cls.company.id,
                "company_ids": [Command.set(cls.company.ids)],
                "group_ids": [
                    Command.set(
                        cls.env.ref("equipment_operations_account.group_finance").ids
                    )
                ],
            }
        )

    def _posted_source(self, account, amount, tagged=False):
        values = {
            "account_id": account.id,
            "debit": max(0, amount),
            "credit": max(0, -amount),
            "name": "Equipment financial evidence",
        }
        if tagged:
            values["equipment_operation_equipment_id"] = self.equipment.id
        move = self.env["account.move"].create(
            {
                "journal_id": self.company_data["default_journal_misc"].id,
                "line_ids": [
                    Command.create(values),
                    Command.create(
                        {
                            "account_id": self.company_data[
                                "default_account_assets"
                            ].id,
                            "debit": max(0, -amount),
                            "credit": max(0, amount),
                        }
                    ),
                ],
            }
        )
        move.action_post()
        return move.line_ids.filtered(lambda line: line.account_id == account)

    def _service_invoice(self):
        order, log = self._approved_billable_log()
        customer = self.env["res.partner"].create(
            {"name": "External Finance Test Customer"}
        )
        order.request_id._workflow_write({"customer_id": customer.id})
        sale = self.env["sale.order"].browse(log.action_prepare_sale()["res_id"])
        sale.action_confirm()
        invoice = sale._create_invoices()
        invoice.action_post()
        return invoice, log

    def _new_account(self, kind, code):
        return self.env["account.account"].create(
            {
                "name": code,
                "code": code,
                "account_type": kind,
                "company_ids": [Command.set(self.company.ids)],
            }
        )

    def test_capital_cash_and_roi_require_current_independent_coverage(self):
        invoice, log = self._service_invoice()
        for amount, behavior, nature in [
            (60, "variable", "direct"),
            (40, "fixed", "indirect"),
        ]:
            source = self._posted_source(
                self.company_data["default_account_expense"], amount, tagged=True
            )
            cost = self.env["equipment.operation.cost"].create(
                {
                    "equipment_id": self.equipment.id,
                    "location_id": self.location.id,
                    "basis": "actual",
                    "source_line_id": source.id,
                    "cost_behavior": behavior,
                    "allocation_nature": nature,
                }
            )
            cost.action_approve()
        capital_source = self._posted_source(
            self._new_account("asset_fixed", "EQCAP01"), 1000, tagged=True
        )
        capital = self.env["equipment.operation.investment"].create(
            {
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "source_line_id": capital_source.id,
            }
        )
        with self.assertRaises(UserError):
            capital.action_approve()
        capital.with_user(self.finance_reviewer).action_approve()
        cash_source = self._posted_source(
            self._new_account("asset_cash", "EQBANK01"), 50, tagged=True
        )
        cash = self.env["equipment.operation.cashflow"].create(
            {
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "source_line_id": cash_source.id,
            }
        )
        cash.with_user(self.finance_reviewer).action_approve()
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": invoice.invoice_date,
                "date_to": invoice.invoice_date,
            }
        )
        self.assertEqual(dashboard.capital_invested, 1000)
        self.assertEqual(dashboard.contribution, 140)
        self.assertEqual(dashboard.gross_profit, 140)
        self.assertFalse(dashboard.roi_defined)
        review = self.env["equipment.operation.cost.review"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": invoice.invoice_date,
                "date_to": invoice.invoice_date,
                "completeness_attested": True,
            }
        )
        review.with_user(self.finance_reviewer).action_approve()
        dashboard.invalidate_recordset()
        self.assertTrue(dashboard.financial_coverage_current)
        self.assertEqual(dashboard.roi_percent, 10)
        self.assertEqual(
            dashboard.break_even_revenue, self.company.currency_id.round(40 / 0.7)
        )
        self.assertAlmostEqual(dashboard.annualized_cash_payback_years, 20 / 365)
        # A later posted tagged cost invalidates the exact certified evidence snapshot.
        self._posted_source(
            self.company_data["default_account_expense"], 1, tagged=True
        )
        dashboard.invalidate_recordset()
        self.assertFalse(dashboard.financial_coverage_current)
        self.assertFalse(dashboard.roi_defined)
        self.assertFalse(dashboard.payback_defined)

    def test_unallocated_tagged_expense_blocks_coverage_and_operators_cannot_read_capital(
        self,
    ):
        today = fields.Date.today()
        self._posted_source(
            self.company_data["default_account_expense"], 100, tagged=True
        )
        review = self.env["equipment.operation.cost.review"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": today,
                "date_to": today,
                "completeness_attested": True,
            }
        )
        with self.assertRaises(UserError):
            review.with_user(self.finance_reviewer).action_approve()
        with self.assertRaises(AccessError):
            self.env["equipment.operation.investment"].with_user(self.operator).search(
                []
            )
        with self.assertRaises(AccessError):
            self.env["equipment.operation.cashflow"].with_user(self.operator).search([])

    def test_native_credit_note_reduces_service_revenue_and_duplicate_quantity_is_blocked(
        self,
    ):
        invoice, log = self._service_invoice()
        source_line = log.sale_line_ids
        duplicate = invoice.copy({"invoice_date": invoice.invoice_date})
        duplicate.invoice_line_ids.sale_line_ids = source_line
        with self.assertRaises(ValidationError), self.cr.savepoint():
            duplicate.action_post()
        refund = invoice._reverse_moves(
            [{"date": invoice.date, "invoice_date": invoice.invoice_date}]
        )
        refund.action_post()
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": invoice.invoice_date,
                "date_to": invoice.invoice_date,
            }
        )
        self.assertEqual(dashboard.posted_external_revenue, 0)
        with self.assertRaises(UserError):
            invoice.invoice_line_ids.filtered(
                "equipment_operation_equipment_id"
            ).quantity = 3

    def test_executive_financial_read_has_no_cost_approval_permission(self):
        invoice, log = self._service_invoice()
        executive = self.env["res.users"].create(
            {
                "name": "Equipment Executive",
                "login": "eq-executive-test",
                "company_id": self.company.id,
                "company_ids": [Command.set(self.company.ids)],
                "group_ids": [
                    Command.set(
                        self.env.ref(
                            "equipment_operations_management.group_executive"
                        ).ids
                    )
                ],
            }
        )
        dashboard = (
            self.env["equipment.operation.dashboard"]
            .with_user(executive)
            .create(
                {
                    "equipment_id": self.equipment.id,
                    "date_from": invoice.invoice_date,
                    "date_to": invoice.invoice_date,
                }
            )
        )
        self.assertEqual(
            dashboard.read(["posted_external_revenue"])[0]["posted_external_revenue"],
            200,
        )
        self.assertFalse(
            executive.has_group("equipment_operations_account.group_finance")
        )
        with self.assertRaises(AccessError):
            self.env["equipment.operation.cost.rule"].with_user(executive).create(
                {"name": "Forbidden executive allocation rule"}
            )

    def test_native_accountant_without_equipment_role_can_post_unrelated_invoice(self):
        accountant = self.env["res.users"].create(
            {
                "name": "Native Accountant",
                "login": "eq-native-accountant-test",
                "company_id": self.company.id,
                "company_ids": [Command.set(self.company.ids)],
                "group_ids": [
                    Command.set(self.env.ref("account.group_account_invoice").ids)
                ],
            }
        )
        partner = self.env["res.partner"].create({"name": "Unrelated Native Customer"})
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": partner.id,
                "invoice_date": fields.Date.today(),
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Ordinary native service",
                            "account_id": self.company_data[
                                "default_account_revenue"
                            ].id,
                            "quantity": 1,
                            "price_unit": 10,
                            "tax_ids": [Command.clear()],
                        }
                    )
                ],
            }
        )
        invoice.with_user(accountant).action_post()
        self.assertEqual(invoice.state, "posted")
        self.assertFalse(
            accountant.has_group("equipment_operations_management.group_requester")
        )
