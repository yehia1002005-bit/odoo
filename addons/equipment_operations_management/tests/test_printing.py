from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestControlledPrinting(TransactionCase):
    def test_report_field_contracts(self):
        reports = self.env['ir.actions.report'].search([
            ('report_name', 'like', 'equipment_operations_%')])
        for report in reports:
            model = self.env.get('report.' + report.report_name)
            if model is None or not getattr(model, '_report_fields', None):
                continue
            self.assertEqual(model._report_model, report.model)
            for field in model._report_fields:
                self.assertIn(field, self.env[report.model]._fields)
            self.assertTrue(report.group_ids)

    def test_request_report_enforces_record_access_and_arabic(self):
        site = self.env['equipment.operation.location'].create({'name': 'Print site', 'code': 'PRINT'})
        category = self.env['maintenance.equipment.category'].create({'name': 'Print category'})
        operation_type = self.env['equipment.operation.type'].create({'name': 'Print operation'})
        request = self.env['equipment.operation.request'].create({
            'location_id': site.id, 'operation_type_id': operation_type.id,
            'category_id': category.id, 'purpose': 'Print verification',
            'planned_start': '2026-12-12 08:00:00', 'planned_end': '2026-12-12 10:00:00',
            'uom_id': self.env.ref('uom.product_uom_hour').id,
        })
        service = self.env['report.equipment_operations_management.operation_request']
        values = service._get_report_values(request.ids)
        self.assertEqual(values['docs'], request)
        self.assertTrue(values['print_documents'][0]['cells'])
        outsider = self.env['res.users'].create({
            'name': 'Printing outsider', 'login': 'printing-outsider',
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)],
        })
        with self.assertRaises(AccessError):
            service.with_user(outsider)._get_report_values(request.ids)
        # Fresh Odoo databases do not have Arabic activated by default.
        arabic = self.env['res.lang']._activate_lang('ar_001')
        self.assertTrue(arabic.active, 'Arabic must be active before rendering the RTL report')
        html, _ = self.env['ir.actions.report'].with_context(lang=arabic.code)._render_qweb_html(
            'equipment_operations_management.operation_request', request.ids)
        self.assertIn(b'Print verification', html)
        self.assertIn(b'dir="rtl"', html)

    def test_undefined_ratios_are_not_zero(self):
        if 'equipment.operation.dashboard' not in self.env:
            return
        dashboard = self.env['equipment.operation.dashboard'].create({})
        service = self.env['report.equipment_operations_dashboard.executive']
        cells = dict(service._get_report_values(dashboard.ids)['print_documents'][0]['cells'])
        self.assertIn('—', cells.values())

    def test_qualification_reminders_are_idempotent(self):
        from datetime import timedelta
        from odoo import fields
        category = self.env['maintenance.equipment.category'].create({'name': 'Renewal test'})
        qualification = self.env['equipment.operation.operator.qualification'].create({
            'operator_id': self.env.ref('base.user_admin').id, 'category_id': category.id,
            'certificate': 'Renewal test', 'valid_from': fields.Date.today(),
            'valid_until': fields.Date.today() + timedelta(days=5),
        })
        qualification._cron_qualification_renewal()
        qualification._cron_qualification_renewal()
        self.assertEqual(len(qualification.activity_ids), 1)

    def test_specialized_dashboard_perspectives(self):
        if 'equipment.operation.dashboard' not in self.env:
            return
        selection = dict(self.env['equipment.operation.dashboard'].fields_get(['perspective'])['perspective']['selection'])
        self.assertIn('operations', selection)
        if 'equipment.operation.cost' in self.env:
            self.assertIn('cost', selection)

    def test_financial_printing_uses_native_currency_and_field_permissions(self):
        if 'equipment.operation.cost' not in self.env:
            return
        dashboard = self.env['equipment.operation.dashboard'].create({})
        service = self.env['report.equipment_operations_account.profitability']
        self.assertTrue(service._get_report_values(dashboard.ids)['print_documents'][0]['cells'])
        operator = self.env['res.users'].create({
            'name': 'Report operator', 'login': 'report-finance-operator',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_requester').ids)],
        })
        own_dashboard = self.env['equipment.operation.dashboard'].with_user(operator).create({})
        with self.assertRaises(AccessError):
            service.with_user(operator)._get_report_values(own_dashboard.ids)
