from datetime import timedelta
from freezegun import freeze_time
from odoo.tests import tagged
from odoo.addons.equipment_operations_management.tests.test_execution import (
    TestEquipmentExecution,
)


@tagged("post_install", "-at_install")
class TestEnergyDashboard(TestEquipmentExecution):
    def test_operator_records_only_assigned_energy_and_cannot_approve(self):
        from odoo import Command
        from odoo.exceptions import AccessError

        order, log = self._running_order_log()
        product = self.env["product.product"].create(
            {
                "name": "Operator diesel",
                "uom_id": self.env.ref("uom.product_uom_litre").id,
            }
        )
        measurement = (
            self.env["equipment.operation.fuel.log"]
            .with_user(self.operator)
            .create(
                {
                    "operation_log_id": log.id,
                    "location_id": self.location.id,
                    "product_id": product.id,
                    "measured_quantity": 5,
                    "evidence_reference": "OPERATOR-ENERGY-OWN",
                }
            )
        )
        measurement.measured_quantity = 6
        self.assertEqual(measurement.measured_quantity, 6)
        with self.assertRaises(AccessError):
            measurement.write({'variance_defined': True})
        with self.assertRaises(AccessError):
            measurement.action_approve()
        self.requester.group_ids = [
            Command.link(
                self.env.ref("equipment_operations_management.group_operator").id
            )
        ]
        with self.assertRaises(AccessError):
            measurement.with_user(self.requester).write({"measured_quantity": 99})
        self.assertEqual(measurement.measured_quantity, 6)

    def test_measured_energy_keeps_products_and_units_separate(self):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.start + timedelta(hours=2)):
            log.action_finish()
            log.action_submit()
        log.with_user(self.env.user).action_approve()
        for index, (unit, quantity) in enumerate(
            [
                (self.env.ref("uom.product_uom_litre"), 30),
                (self.env.ref("uom.product_uom_unit"), 4),
            ]
        ):
            product = self.env["product.product"].create(
                {"name": f"Energy {index}", "uom_id": unit.id}
            )
            measurement = self.env["equipment.operation.fuel.log"].create(
                {
                    "location_id": self.location.id,
                    "operation_log_id": log.id,
                    "product_id": product.id,
                    "measured_quantity": quantity,
                    "evidence_reference": f"Measured dashboard {index}",
                }
            )
            self.assertFalse(measurement.variance_defined)
            measurement.action_approve()
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "date_from": self.start.date(),
                "date_to": self.start.date(),
                "equipment_id": self.equipment.id,
                "perspective": "fuel",
            }
        )
        self.assertEqual(dashboard.fuel_workspace['uncomparable_measurements'], 2)
        self.assertEqual(len(dashboard.energy_rows), 2)
        self.assertEqual(
            sorted(row["quantity"] for row in dashboard.energy_rows), [4, 30]
        )
        self.assertEqual(len({row["unit"] for row in dashboard.energy_rows}), 2)
        action = dashboard.action_open_energy_measurements()
        self.assertEqual(
            self.env[action["res_model"]].search_count(action["domain"]), 2
        )
