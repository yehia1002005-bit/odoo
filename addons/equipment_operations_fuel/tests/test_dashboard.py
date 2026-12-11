from datetime import timedelta
from freezegun import freeze_time
from odoo.tests import tagged
from odoo.addons.equipment_operations_management.tests.test_execution import (
    TestEquipmentExecution,
)


@tagged("post_install", "-at_install")
class TestEnergyDashboard(TestEquipmentExecution):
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
            measurement.action_approve()
        dashboard = self.env["equipment.operation.dashboard"].create(
            {
                "date_from": self.start.date(),
                "date_to": self.start.date(),
                "equipment_id": self.equipment.id,
                "perspective": "fuel",
            }
        )
        self.assertEqual(len(dashboard.energy_rows), 2)
        self.assertEqual(
            sorted(row["quantity"] for row in dashboard.energy_rows), [4, 30]
        )
        self.assertEqual(len({row["unit"] for row in dashboard.energy_rows}), 2)
        action = dashboard.action_open_energy_measurements()
        self.assertEqual(
            self.env[action["res_model"]].search_count(action["domain"]), 2
        )
