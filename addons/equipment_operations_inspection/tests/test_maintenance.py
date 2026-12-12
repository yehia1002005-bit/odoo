from datetime import timedelta
from freezegun import freeze_time
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.addons.equipment_operations_management.tests.test_execution import (
    TestEquipmentExecution,
)


@tagged("post_install", "-at_install")
class TestEquipmentMaintenance(TestEquipmentExecution):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reviewer = cls.env["res.users"].create(
            {
                "name": "Independent safety manager",
                "login": "eq-safety-reviewer",
                "company_id": cls.company.id,
                "company_ids": [Command.set(cls.company.ids)],
                "group_ids": [
                    Command.set(
                        cls.env.ref("equipment_operations_management.group_manager").ids
                    )
                ],
            }
        )
        cls.done_stage = cls.env["maintenance.stage"].search(
            [("done", "=", True)], limit=1
        )

    def test_meter_plan_creates_once_blocks_due_and_advances_on_native_completion(self):
        plan = self.env["equipment.operation.maintenance.plan"].create(
            {
                "name": "100 hour service",
                "equipment_id": self.equipment.id,
                "meter_id": self.meter.id,
                "interval": 100,
            }
        )
        order = self._order()
        self.env["equipment.operation.meter.reading"].create(
            {"meter_id": self.meter.id, "value": 100}
        )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(order)
        plan.action_check_due()
        request = plan.last_request_id
        self.assertTrue(request)
        plan.action_check_due()
        self.assertEqual(plan.last_request_id, request)
        self.assertEqual(request.maintenance_type, "preventive")
        request.stage_id = self.done_stage
        self.assertEqual(plan.next_due_value, 200)
        self._assign(order)
        # Re-opening/re-closing one native job cannot advance the counter twice.
        request.stage_id = self.env["maintenance.stage"].search(
            [("done", "=", False)], limit=1
        )
        request.stage_id = self.done_stage
        self.assertEqual(plan.next_due_value, 200)

    def test_required_certificate_full_period_and_site_timezone(self):
        kind = self.env["equipment.operation.certificate.type"].create(
            {"name": "Annual inspection"}
        )
        self.category.required_certificate_type_ids = kind
        self.location.timezone = "Pacific/Kiritimati"
        order = self._order()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(order)
        certificate = self.env["equipment.operation.certificate"].create(
            {
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "type_id": kind.id,
                "reference": "CERT-1",
                "valid_from": self.start.date(),
                "valid_until": self.start.date(),
            }
        )
        with self.assertRaises(UserError):
            certificate.action_verify()
        certificate.with_user(self.reviewer).action_verify()
        # UTC Jan 1 12:00 is Jan 2 02:00 at this site.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(order)
        extended = self.env["equipment.operation.certificate"].create(
            {
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "type_id": kind.id,
                "reference": "CERT-2",
                "valid_from": self.start.date(),
                "valid_until": self.start.date() + timedelta(days=1),
            }
        )
        extended.with_user(self.reviewer).action_verify()
        self._assign(order)

    def test_failure_repair_recovery_and_independent_approval(self):
        order, log = self._running_order_log()
        case = (
            self.env["equipment.operation.downtime"]
            .with_user(self.operator)
            .create(
                {
                    "equipment_id": self.equipment.id,
                    "operation_log_id": log.id,
                    "location_id": self.location.id,
                    "reason": "technical",
                }
            )
        )
        with freeze_time(self.start):
            case.action_start()
        self.assertEqual(self.equipment.operation_state, "broken")
        self.assertTrue(case.maintenance_id)
        with self.assertRaises(ValidationError):
            self.equipment.action_mark_available()
        with self.assertRaises(AccessError):
            case.write({"start": self.start})
        with self.assertRaises(AccessError):
            case.maintenance_id.with_user(self.operator).write(
                {"stage_id": self.done_stage.id}
            )
        with freeze_time(self.start + timedelta(hours=1)):
            case.with_user(self.env.user).action_start_repair()
        case.maintenance_id.with_user(self.env.user).stage_id = self.done_stage
        case.with_user(
            self.env.user
        ).corrective_action = (
            "Replaced leaking hose; tested pressure and safety controls."
        )
        with freeze_time(self.start + timedelta(hours=3)):
            case.with_user(self.env.user).action_restore()
        with self.assertRaises(UserError):
            case.with_user(self.env.user).action_approve()
        case.with_user(self.reviewer).action_approve()
        self.assertEqual(case.downtime_hours, 3)
        self.assertEqual(case.repair_hours, 2)
        self.assertEqual(self.equipment.operation_state, "available")
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": self.start.date(),
                "date_to": self.start.date(),
            }
        )
        self.assertEqual(dashboard.failure_count, 1)
        self.assertEqual(dashboard.mttr_hours, 2)
        self.assertFalse(dashboard.mtbf_defined)
        self.assertIn(
            case,
            self.env["equipment.operation.downtime"].search(
                dashboard.action_open_failures()["domain"]
            ),
        )

    def test_critical_incident_blocks_until_independent_safety_review(self):
        incident = (
            self.env["equipment.operation.incident"]
            .with_user(self.operator)
            .create(
                {
                    "equipment_id": self.equipment.id,
                    "location_id": self.location.id,
                    "description": "Unsafe outrigger condition",
                    "severity": "critical",
                    "kind": "near_miss",
                }
            )
        )
        incident.action_report()
        self.assertEqual(self.equipment.operation_state, "inspection")
        with self.assertRaises(ValidationError):
            self.equipment.action_mark_available()
        with self.assertRaises(AccessError):
            incident.read(["injury_notes"])
        incident.with_user(
            self.env.user
        ).corrective_action = (
            "Stabilized ground and independently inspected outriggers."
        )
        incident.with_user(self.reviewer).action_close()
        self.assertEqual(self.equipment.operation_state, "available")

    def test_certificate_alert_is_idempotent_and_native_calendar_recurrence_remains(
        self,
    ):
        kind = self.env["equipment.operation.certificate.type"].create(
            {"name": "Insurance", "alert_days": 30}
        )
        today = fields.Date.today()
        certificate = self.env["equipment.operation.certificate"].create(
            {
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "type_id": kind.id,
                "reference": "INS-1",
                "valid_from": today,
                "valid_until": today + timedelta(days=5),
            }
        )
        certificate.with_user(self.reviewer).action_verify()
        certificate._cron_renewal_alerts()
        certificate._cron_renewal_alerts()
        self.assertEqual(len(certificate.activity_ids), 1)
        request = self.env["maintenance.request"].create(
            {
                "name": "Monthly safety service",
                "equipment_id": self.equipment.id,
                "maintenance_type": "preventive",
                "recurring_maintenance": True,
                "repeat_interval": 1,
                "repeat_unit": "month",
                "repeat_type": "forever",
                "schedule_date": self.start,
                "schedule_end": self.start + timedelta(hours=2),
            }
        )
        request.stage_id = self.done_stage
        following = self.env["maintenance.request"].search(
            [("equipment_id", "=", self.equipment.id), ("id", "!=", request.id)]
        )
        self.assertEqual(len(following), 1)
        self.assertEqual(following.schedule_date.month, 2)

    def test_replacement_preserves_remaining_maintenance_interval(self):
        plan = self.env["equipment.operation.maintenance.plan"].create(
            {
                "name": "100 hour interval",
                "equipment_id": self.equipment.id,
                "meter_id": self.meter.id,
                "interval": 100,
            }
        )
        self.env["equipment.operation.meter.reading"].create(
            {"meter_id": self.meter.id, "date": self.start, "value": 80}
        )
        replacement = self.env["equipment.operation.meter.replacement"].create(
            {
                "meter_id": self.meter.id,
                "new_meter_name": "New hour counter",
                "closing_value": 80,
                "initial_value": 10,
                "reason": "Counter replacement retaining service history",
            }
        )
        replacement.action_submit()
        with freeze_time(self.start + timedelta(hours=1)):
            replacement.with_user(self.reviewer).action_approve()
        self.assertFalse(plan.active)
        new = self.env["equipment.operation.maintenance.plan"].search(
            [("replaces_plan_id", "=", plan.id)]
        )
        self.assertEqual(len(new), 1)
        self.assertEqual(new.meter_id, replacement.new_meter_id)
        self.assertEqual(new.next_due_value, 30)
        self.assertEqual(new.replacement_document_id, replacement)
