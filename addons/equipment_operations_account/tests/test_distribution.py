from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from .test_cost import TestEquipmentCost


@tagged("post_install", "-at_install")
class TestEquipmentDistribution(TestEquipmentCost):
    def test_distribution_preserves_currency_total_and_reverses_without_journals(self):
        self.equipment.copy({"operation_code": "DIST-B", "serial_no": False})
        self.equipment.copy({"operation_code": "DIST-C", "serial_no": False})
        move, source = self._expense()
        move.action_post()
        rule = self.env["equipment.operation.cost.rule"].create(
            {
                "name": "Equal insurance allocation",
                "category_id": self.category.id,
                "driver": "equal",
                "kind": "insurance",
            }
        )
        today = fields.Date.today()
        batch = self.env["equipment.operation.cost.distribution"].create(
            {
                "location_id": self.location.id,
                "rule_id": rule.id,
                "source_line_id": source.id,
                "date_from": today,
                "date_to": today,
            }
        )
        journal_count = self.env["account.move"].search_count([])
        batch.action_distribute()
        self.assertEqual(len(batch.cost_ids), 3)
        self.assertAlmostEqual(sum(batch.cost_ids.mapped("actual_amount")), 100)
        self.assertEqual(
            sorted(batch.cost_ids.mapped("actual_amount")), [33.33, 33.33, 33.34]
        )
        batch.action_distribute()
        self.assertEqual(len(batch.cost_ids), 3)
        self.assertEqual(self.env["account.move"].search_count([]), journal_count)
        batch.reversal_reason = "Independent review requested another allocation driver"
        batch.action_reverse()
        self.assertTrue(all(cost.state == "reversed" for cost in batch.cost_ids))
        self.assertEqual(self.env["account.move"].search_count([]), journal_count)

    def test_capacity_driver_uses_approved_hours_and_zero_driver_is_rejected(self):
        other = self.equipment.copy(
            {"operation_code": "DIST-OTHER", "serial_no": False}
        )
        today = fields.Date.today()
        for asset, hours in [(self.equipment, 6), (other, 2)]:
            capacity = self.env["equipment.operation.capacity"].create(
                {
                    "equipment_id": asset.id,
                    "location_id": self.location.id,
                    "date": today,
                    "planned_hours": 8,
                    "available_hours": hours,
                }
            )
            capacity.action_approve()
        move, source = self._expense()
        move.action_post()
        rule = self.env["equipment.operation.cost.rule"].create(
            {
                "name": "Capacity allocation",
                "category_id": self.category.id,
                "driver": "capacity",
            }
        )
        batch = self.env["equipment.operation.cost.distribution"].create(
            {
                "location_id": self.location.id,
                "rule_id": rule.id,
                "source_line_id": source.id,
                "date_from": today,
                "date_to": today,
            }
        )
        batch.action_distribute()
        self.assertEqual(
            batch.cost_ids.filtered(
                lambda cost: cost.equipment_id == self.equipment
            ).actual_amount,
            75,
        )
        self.assertEqual(
            batch.cost_ids.filtered(
                lambda cost: cost.equipment_id == other
            ).actual_amount,
            25,
        )
        repeated = self.env["equipment.operation.cost.distribution"].create(
            {
                "location_id": self.location.id,
                "rule_id": rule.id,
                "source_line_id": source.id,
                "date_from": today,
                "date_to": today,
            }
        )
        with self.assertRaises(ValidationError):
            repeated.action_distribute()
        another_move, another_source = self._expense()
        another_move.action_post()
        rule.driver = "operating"
        empty = self.env["equipment.operation.cost.distribution"].create(
            {
                "location_id": self.location.id,
                "rule_id": rule.id,
                "source_line_id": another_source.id,
                "date_from": today,
                "date_to": today,
            }
        )
        with self.assertRaises(UserError):
            empty.action_distribute()
