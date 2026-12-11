from datetime import timedelta
from freezegun import freeze_time
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from .test_commercial import TestEquipmentCommercial


@tagged("post_install", "-at_install")
class TestEquipmentRental(TestEquipmentCommercial):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.commercial_reviewer = cls.env["res.users"].create(
            {
                "name": "Rental Approver",
                "login": "eq-rental-reviewer",
                "company_id": cls.company.id,
                "company_ids": [Command.set(cls.company.ids)],
                "group_ids": [
                    Command.set(
                        cls.env.ref(
                            "equipment_operations_commercial.group_commercial"
                        ).ids
                    )
                ],
            }
        )

    def _customer_log(self):
        order, log = self._approved_billable_log()
        customer = self.env["res.partner"].create({"name": "Contract Customer"})
        order.request_id._workflow_write({"customer_id": customer.id})
        return order, log

    def _rental(self, **kwargs):
        self.equipment.ownership = "rented"
        product = self.env["product.product"].create(
            {
                "name": "Rental Settlement Service",
                "type": "service",
                "purchase_method": "purchase",
                "supplier_taxes_id": [Command.clear()],
                "property_account_expense_id": self.company_data[
                    "default_account_expense"
                ].id,
            }
        )
        supplier = self.env["res.partner"].create({"name": "Rental Equipment Owner"})
        vals = {
            "supplier_id": supplier.id,
            "equipment_id": self.equipment.id,
            "product_id": product.id,
            "location_id": self.location.id,
            "start": self.start,
            "end": self.end,
            "base_amount": 100,
            "included_hours": 0.5,
            "overtime_rate": 20,
            "operator_amount": 30,
        }
        vals.update(kwargs)
        return self.env["equipment.operation.rental"].create(vals)

    def test_rate_snapshot_and_native_currency_conversion(self):
        order, log = self._customer_log()
        foreign = self.env["res.currency"].create(
            {"name": "EQX", "symbol": "EQX", "rounding": 0.01}
        )
        self.env["res.currency.rate"].create(
            {
                "currency_id": foreign.id,
                "company_id": self.company.id,
                "name": self.start.date(),
                "rate": 2,
            }
        )
        rate = self.env["equipment.operation.rate"].create(
            {
                "name": "Customer Hourly",
                "category_id": self.category.id,
                "customer_id": order.request_id.customer_id.id,
                "location_id": self.location.id,
                "product_id": log.service_product_id.id,
                "basis": "operating",
                "currency_id": foreign.id,
                "price_unit": 400,
                "valid_from": "2026-01-01",
                "valid_until": "2028-12-31",
            }
        )
        log.action_apply_rate()
        rate.price_unit = 600
        sale = self.env["sale.order"].browse(log.action_prepare_sale()["res_id"])
        expected = foreign._convert(400, sale.currency_id, self.company, log.date)
        self.assertAlmostEqual(log.sale_line_ids.price_unit, expected)
        self.assertEqual(log.applied_rate_price, 400)
        with self.assertRaises(UserError):
            log.action_apply_rate()
        with self.assertRaises(AccessError):
            log.with_user(self.operator).write({"billing_period_hours": 0.1})

    def test_contract_period_price_uses_defined_operating_hours(self):
        order, log = self._customer_log()
        service = log.service_product_id.copy(
            {
                "name": "Contract Day Service",
                "uom_id": self.env.ref("uom.product_uom_unit").id,
            }
        )
        self.env["equipment.operation.rate"].create(
            {
                "name": "Eight operating hours per contract day",
                "product_id": service.id,
                "basis": "day",
                "period_hours": 8,
                "price_unit": 1000,
                "valid_from": "2026-01-01",
                "valid_until": "2028-12-31",
            }
        )
        log.action_apply_rate()
        log.action_prepare_sale()
        self.assertEqual(log.sale_line_ids.product_uom_qty, 0.25)
        self.assertEqual(log.sale_line_ids.price_subtotal, 250)

    def test_later_approved_shift_can_be_billed_after_first_invoice(self):
        order, first = self._customer_log()
        sale = self.env["sale.order"].browse(first.action_prepare_sale()["res_id"])
        sale.action_confirm()
        invoice = sale._create_invoices()
        invoice.action_post()
        second = (
            self.env["equipment.operation.log"]
            .with_user(self.operator)
            .create({"assignment_id": first.assignment_id.id})
        )
        with freeze_time(self.start + timedelta(hours=2)):
            second.action_start()
        with freeze_time(self.start + timedelta(hours=3)):
            second.action_finish()
            second.action_submit()
        second = second.with_user(self.env.user)
        second.action_approve()
        second.write({"service_product_id": first.service_product_id.id})
        self.assertEqual(second.action_prepare_sale()["res_id"], sale.id)
        later = sale._create_invoices()
        later.action_post()
        self.assertEqual(later.amount_untaxed, 100)
        self.assertEqual(len(sale.invoice_ids), 2)
        with self.assertRaises(UserError):
            sale._create_invoices()

    def test_rental_settlement_clips_boundary_and_posts_native_bill_once(self):
        order, log = self._customer_log()
        rental = self._rental(
            start=self.start + timedelta(hours=1), end=self.start + timedelta(hours=2)
        )
        with self.assertRaises(UserError):
            rental.action_approve()
        rental.with_user(self.commercial_reviewer).action_approve()
        with freeze_time(self.start + timedelta(hours=3)):
            action = rental.action_prepare_settlement()
            self.assertEqual(
                action["res_id"], rental.action_prepare_settlement()["res_id"]
            )
        self.assertEqual(rental.operating_hours, 1)
        self.assertEqual(rental.extra_hours, 0.5)
        self.assertEqual(rental.settlement_amount, 140)
        self.assertIn(log, rental.source_log_ids)
        purchase = rental.purchase_id
        purchase.button_confirm()
        purchase.action_create_invoice()
        bill = purchase.invoice_ids
        self.assertEqual(len(bill), 1)
        bill.invoice_date = fields.Date.today()
        bill.action_post()
        expense = bill.invoice_line_ids.filtered("equipment_operation_equipment_id")
        self.assertEqual(expense.equipment_operation_equipment_id, self.equipment)
        self.assertEqual(expense.price_subtotal, 140)
        with self.assertRaises(AccessError):
            rental.write({"settlement_amount": 1})

    def test_rental_contract_overlap_and_early_settlement_are_rejected(self):
        first = self._rental()
        first.with_user(self.commercial_reviewer).action_approve()
        second = self._rental()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            second.with_user(self.commercial_reviewer).action_approve()
        with freeze_time(self.start):
            with self.assertRaises(UserError):
                first.action_prepare_settlement()
