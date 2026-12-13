from datetime import timedelta
from freezegun import freeze_time
from odoo.tests import tagged
from odoo.addons.equipment_operations_management.tests.test_execution import (
    TestEquipmentExecution,
)


@tagged("post_install", "-at_install")
class TestEquipmentDashboard(TestEquipmentExecution):
    def test_native_spreadsheet_has_live_approved_sources_without_sample_data(self):
        import json

        dashboard = self.env.ref(
            "equipment_operations_dashboard.operations_spreadsheet"
        )
        snapshot = json.loads(dashboard._get_serialized_readonly_dashboard())[
            "snapshot"
        ]
        pivot = snapshot["pivots"]["1"]
        self.assertEqual(pivot["model"], "equipment.operation.log")
        self.assertEqual(pivot["domain"], [["state", "=", "approved"]])
        self.assertFalse(dashboard.sample_dashboard_file_path)
        self.assertIn("PIVOT.VALUE", snapshot["sheets"][0]["cells"]["B3"])

    def test_live_capacity_based_utilization_and_drill_down(self):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.start + timedelta(hours=2)):
            log.action_finish()
            log.action_submit()
        log.with_user(self.env.user).action_approve()
        self.equipment.invalidate_recordset()
        self.assertEqual(self.equipment.approved_operating_hours, 2)
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "equipment_id": self.equipment.id,
                "date_from": self.start.date(),
                "date_to": self.start.date(),
            }
        )
        self.assertEqual(dashboard.operating_hours, 2)
        self.assertFalse(dashboard.utilization_defined)
        capacity = self.env["equipment.operation.capacity"].create(
            {
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "date": self.start.date(),
                "planned_hours": 8,
                "available_hours": 4,
            }
        )
        capacity.action_approve()
        dashboard.invalidate_recordset()
        self.assertTrue(dashboard.capacity_complete)
        self.assertEqual(dashboard.utilization, 50)
        self.assertEqual(dashboard.availability, 50)
        with freeze_time(self.start):
            self.equipment.invalidate_recordset()
            self.assertTrue(self.equipment.operation_month_utilization_defined)
            self.assertEqual(self.equipment.operation_month_utilization, 50)
            self.assertFalse(self.equipment.with_user(self.operator).operation_month_utilization_defined)
        with freeze_time(self.start + timedelta(days=1)):
            self.equipment.invalidate_recordset()
            self.assertFalse(self.equipment.operation_month_utilization_defined)
        action = dashboard.action_open_logs()
        self.assertIn(log, self.env[action["res_model"]].search(action["domain"]))

    def test_productivity_preserves_units_and_activity_filters_disable_capacity_ratios(
        self,
    ):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.start + timedelta(hours=2)):
            log.action_finish()
            log.write({"completed_quantity": 12})
            log.action_submit()
        log.with_user(self.env.user).action_approve()
        self.category.write(
            {"standard_productivity": 3, "operation_uom_id": log.uom_id.id}
        )
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "date_from": self.start.date(),
                "date_to": self.start.date(),
                "equipment_id": self.equipment.id,
            }
        )
        row = dashboard.productivity_rows[0]
        self.assertEqual(row["quantity"], 12)
        self.assertEqual(row["productivity"], 6)
        self.assertEqual(row["standard_attainment"], 200)
        action = dashboard.action_open_productivity(self.category.id, log.uom_id.id)
        self.assertIn(log, self.env[action["res_model"]].search(action["domain"]))
        dashboard.customer_id = self.env["res.partner"].create(
            {"name": "Other customer"}
        )
        self.assertTrue(dashboard.activity_scope_filtered)
        self.assertEqual(dashboard.operating_hours, 0)
        self.assertFalse(dashboard.productivity_rows)
        self.assertFalse(dashboard.utilization_defined)

    def test_dispatch_queues_use_live_records_and_reject_unknown_queue(self):
        from odoo.exceptions import ValidationError

        order = self._order()
        dashboard = self.env["equipment.operation.dashboard"].create(
            {"equipment_id": False}
        )
        self.assertEqual(dashboard.unallocated_request_count, 1)
        action = dashboard.action_open_queue("unallocated")
        self.assertIn(
            order.request_id, self.env[action["res_model"]].search(action["domain"])
        )
        reservation = self._assign(order)
        dashboard.invalidate_recordset()
        self.assertEqual(dashboard.unallocated_request_count, 0)
        reservation.action_cancel()
        dashboard.invalidate_recordset()
        self.assertEqual(dashboard.unallocated_request_count, 1)
        with self.assertRaises(ValidationError):
            dashboard.action_open_queue("__arbitrary_model__")

    def test_overview_navigation_has_one_entry_per_purpose(self):
        parent = self.env.ref('equipment_operations_management.menu_overview')
        entries = self.env['ir.ui.menu'].search([('parent_id', '=', parent.id), ('active', '=', True)])
        self.assertEqual(set(entries.ids), {
            self.env.ref('equipment_operations_dashboard.menu_dashboard').id,
            self.env.ref('equipment_operations_management.menu_dispatch').id,
            self.env.ref('equipment_operations_management.menu_analysis').id,
        })
        self.assertEqual(self.env.ref('equipment_operations_management.menu_dispatch').action,
                         self.env.ref('equipment_operations_dashboard.action_dashboard_dispatch'))
