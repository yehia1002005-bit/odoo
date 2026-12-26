from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.addons.equipment_operations_management.tests.test_dispatch import (
    TestEquipmentDispatch,
)


@tagged("post_install", "-at_install")
class TestEquipmentInspection(TestEquipmentDispatch):
    def _inspection(self):
        template = self.env["equipment.operation.inspection.template"].create(
            {
                "name": "Forklift Prestart",
                "category_id": self.category.id,
                "line_ids": [
                    Command.create({"name": "Braking system", "critical": True})
                ],
            }
        )
        return self.env["equipment.operation.inspection"].create(
            {
                "equipment_id": self.equipment.id,
                "template_id": template.id,
                "location_id": self.location.id,
                "inspector_id": self.requester.id,
            }
        )

    def test_critical_defect_blocks_dispatch_and_requires_maintenance_release(self):
        inspection = self._inspection()
        inspection.line_ids.result = "fail"
        self.assertEqual(self.equipment.operation_state, "inspection")
        order = self._order()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(order)
        with self.assertRaises(ValidationError):
            self.equipment.action_mark_available()
        inspection.action_submit()
        inspection.action_approve()
        first = inspection.action_create_maintenance()
        self.assertEqual(
            first["res_id"], inspection.action_create_maintenance()["res_id"]
        )
        inspection.corrective_action = "Replaced brake assembly and function tested."
        with self.assertRaises(UserError):
            inspection.action_resolve()
        stage = self.env["maintenance.stage"].search([("done", "=", True)], limit=1)
        inspection.maintenance_id.stage_id = stage
        inspection.action_resolve()
        self.assertEqual(self.equipment.operation_state, "available")
        self._assign(order)

    def test_checklist_cannot_be_bypassed_or_forged(self):
        inspection = self._inspection()
        with self.assertRaises(UserError):
            inspection.action_submit()
        with self.assertRaises(AccessError):
            inspection.line_ids.write({"critical": False})
        inspection.line_ids.result = "pass"
        inspection.action_submit()
        with self.assertRaises(AccessError):
            inspection.line_ids.write({"result": "fail"})

    def test_inspection_report_includes_result_snapshots_and_escapes_notes(self):
        inspection = self._inspection()
        inspection.line_ids.write({'result': 'fail', 'note': '<script>FORGED-REPORT</script>'})
        second = self._inspection()
        service = self.env['report.equipment_operations_inspection.inspection'].with_context(lang='en_US')
        values = service._get_report_values((inspection | second).ids)
        first, other = values['print_documents']
        self.assertEqual(first['sections'][0]['rows'][0][:3], ['Braking system', 'Yes', 'Fail'])
        self.assertEqual(other['sections'][0]['rows'][0][2:], ['Pending', ''])
        html, _ = self.env['ir.actions.report'].with_context(lang='en_US')._render_qweb_html(
            'equipment_operations_inspection.inspection', inspection.ids)
        self.assertIn(b'Inspection Checklist Results', html)
        self.assertIn(b'Braking system', html)
        self.assertIn(b'&lt;script&gt;FORGED-REPORT&lt;/script&gt;', html)
        self.assertNotIn(b'<script>FORGED-REPORT</script>', html)
        outsider = self.env['res.users'].create({'name': 'Inspection print outsider',
            'login': 'inspection-print-outsider',
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        with self.assertRaises(AccessError):
            service.with_user(outsider)._get_report_values(inspection.ids)

    def test_form_save_updates_only_owned_draft_checklist_results(self):
        template = self._inspection().template_id
        model = self.env["equipment.operation.inspection"].with_user(self.operator)
        values = {"equipment_id": self.equipment.id, "template_id": template.id,
                  "location_id": self.location.id}
        inspection = model.create(values)
        other = model.create(values)
        line = inspection.line_ids
        inspection.web_save({"line_ids": [Command.update(line.id, {
            "result": "pass", "note": "Brakes checked in operator form"})]},
            specification={"line_ids": {"fields": {"result": {}, "note": {}}}})
        self.assertEqual(line.result, "pass")
        self.assertEqual(line.note, "Brakes checked in operator form")
        forbidden = [Command.create({"name": "Bypass", "result": "pass"}),
                     Command.delete(line.id), Command.unlink(line.id), Command.clear(),
                     Command.link(other.line_ids.id), Command.set(other.line_ids.ids),
                     Command.update(other.line_ids.id, {"result": "pass"}),
                     Command.update(line.id, {"critical": False})]
        for command in forbidden:
            with self.assertRaises(AccessError), self.cr.savepoint():
                inspection.write({"line_ids": [command]})
        inspection.write({"line_ids": [Command.update(line.id, {"result": "fail"})]})
        self.assertEqual(self.equipment.operation_state, "inspection")
        with self.assertRaises(UserError), self.cr.savepoint():
            inspection.write({"line_ids": [Command.update(line.id, {"result": "pass"})]})
        inspection.action_submit()
        with self.assertRaises(AccessError), self.cr.savepoint():
            inspection.write({"line_ids": [Command.update(line.id, {"note": "Rewrite"})]})
