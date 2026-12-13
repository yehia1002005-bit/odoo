from datetime import timedelta
from freezegun import freeze_time
from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.equipment_operations_management.tests.test_execution import (
    TestEquipmentExecution,
)


@tagged("post_install", "-at_install")
class TestEquipmentCommercial(TestEquipmentExecution, AccountTestInvoicingCommon):
    def _approved_billable_log(self):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.start + timedelta(hours=2)):
            log.action_finish()
            log.action_submit()
        log = log.with_user(self.env.user)
        log.action_approve()
        service = self.env["product.product"].create(
            {
                "name": "Forklift Hourly Service",
                "type": "service",
                "invoice_policy": "order",
                "uom_id": self.env.ref("uom.product_uom_hour").id,
                "list_price": 100,
                "taxes_id": [Command.clear()],
                "property_account_income_id": self.company_data[
                    "default_account_revenue"
                ].id,
            }
        )
        log.write({"service_product_id": service.id, "billing_basis": "operating"})
        return order, log

    def test_invoice_once_from_approved_hours(self):
        order, log = self._approved_billable_log()
        customer = self.env["res.partner"].create({"name": "External Customer"})
        order.request_id._workflow_write({"customer_id": customer.id})
        first = log.action_prepare_sale()
        self.assertEqual(first["res_id"], log.action_prepare_sale()["res_id"])
        line = log.sale_line_ids
        self.assertEqual(line.product_uom_qty, 2)
        line.order_id.action_confirm()
        queue = self.env['equipment.operation.dashboard'].create({'company_id': log.company_id.id,
            'date_from': log.date, 'date_to': log.date})
        self.assertEqual(queue.billing_workspace['cards'][0]['value'], 1)
        action = queue.action_open_billing_queue('pending')
        self.assertIn(line, self.env[action['res_model']].search(action['domain']))
        invoice = line.order_id._create_invoices()
        self.assertEqual(len(invoice), 1)
        invoice.action_post()
        source = invoice.invoice_line_ids.filtered(
            lambda l: l.equipment_operation_equipment_id
        )
        self.assertEqual(source.equipment_operation_equipment_id, self.equipment)
        self.assertEqual(source.equipment_operation_order_id, order)
        self.assertEqual(source.price_subtotal, 200)
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": invoice.invoice_date,
                "date_to": invoice.invoice_date,
            }
        )
        self.assertEqual(dashboard.posted_external_revenue, 200)
        self.assertEqual(dashboard.finance_workspace['cards'][0]['value'], 200)
        self.assertEqual(dashboard.billing_workspace['cards'][2]['value'], 1)
        action = dashboard.action_open_billing_queue('posted')
        self.assertEqual(self.env[action['res_model']].search(action['domain']), invoice)
        revenue_action = dashboard.action_open_posted_revenue()
        self.assertIn(source, self.env[revenue_action['res_model']].search(revenue_action['domain']))
        with self.assertRaises(UserError):
            line.order_id._create_invoices()
        with self.assertRaises(UserError):
            line.product_uom_qty = 3

    def test_internal_operations_do_not_create_external_revenue(self):
        order, log = self._approved_billable_log()
        with self.assertRaises(UserError):
            log.action_prepare_sale()

    def test_billing_filters_match_one_invoice_line_not_different_lines(self):
        order, log = self._approved_billable_log()
        customer = self.env['res.partner'].create({'name': 'Scoped billing customer'})
        order.request_id._workflow_write({'customer_id': customer.id})
        log.action_prepare_sale()
        log.sale_line_ids.order_id.action_confirm()
        invoice = log.sale_line_ids.order_id._create_invoices()
        other_site = self.env['equipment.operation.location'].create({'name': 'Other billing site', 'code': 'BILL16'})
        other_asset = self.env['maintenance.equipment'].create({'name': 'Other billing asset',
            'operation_enabled': True, 'operation_code': 'BILL16', 'category_id': self.category.id,
            'operation_location_id': other_site.id})
        request = self._request()
        request.location_id = other_site
        request.action_submit()
        request.action_approve()
        other_order = self.env['equipment.operation.order'].browse(request.action_create_order()['res_id'])
        invoice.write({'invoice_line_ids': [Command.create({'name': 'Other draft service',
            'product_id': log.service_product_id.id, 'quantity': 1, 'price_unit': 100,
            'account_id': self.company_data['default_account_revenue'].id,
            'equipment_operation_equipment_id': other_asset.id,
            'equipment_operation_order_id': other_order.id, 'equipment_revenue_kind': 'service'})]})
        dashboard = self.env['equipment.operation.dashboard'].create({'company_id': invoice.company_id.id,
            'date_from': invoice.date, 'date_to': invoice.date,
            'equipment_id': self.equipment.id, 'location_id': other_site.id})
        self.assertFalse(dashboard._billing_invoice_ids())
        self.assertEqual(dashboard.billing_workspace['cards'][1]['value'], 0)
        dashboard.location_id = self.location
        self.assertEqual(dashboard._billing_invoice_ids(), invoice.ids)

    def test_service_rate_scope_overlap_and_reactivation_are_controlled(self):
        order, log = self._approved_billable_log()
        values = {'name': 'Base rate', 'valid_from': log.date, 'valid_until': log.date,
                  'product_id': log.service_product_id.id, 'price_unit': 100}
        Rate = self.env['equipment.operation.rate']
        officer = self.env['res.users'].create({'name': 'Ordinary commercial officer',
            'login': 'rate-scope-officer', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('equipment_operations_commercial.group_commercial').ids)]})
        rate = Rate.with_user(officer).create(values)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Rate.create(dict(values, name='Duplicate period'))
        rate.active = False
        replacement = Rate.create(dict(values, name='Replacement'))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            rate.active = True
        replacement.sequence = 20
        rate.active = True
        # Different explicit priorities remain a supported fallback policy.
        self.assertTrue(rate.active and replacement.active)

    def test_ambiguous_matching_rates_cannot_choose_by_record_id(self):
        order, log = self._approved_billable_log()
        values = {'name': 'Generic rate', 'valid_from': log.date, 'valid_until': log.date,
                  'product_id': log.service_product_id.id, 'price_unit': 100}
        Rate = self.env['equipment.operation.rate']
        Rate.create(values)
        specific = Rate.create(dict(values, name='Category rate', category_id=self.category.id, price_unit=150))
        with self.assertRaises(UserError):
            log.action_apply_rate()
        self.assertFalse(log.rate_id)
        specific.sequence = 5
        log.action_apply_rate()
        self.assertEqual(log.rate_id, specific)
        self.assertEqual(log.applied_rate_price, 150)
