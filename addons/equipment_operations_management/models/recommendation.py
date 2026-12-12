from odoo import fields, models, _


class Equipment(models.Model):
    _inherit = "maintenance.equipment"

    dispatch_hour_cost = fields.Float(
        string="Estimated Dispatch Cost per Hour",
        groups="equipment_operations_management.group_dispatcher",
    )
    dispatch_cost_known = fields.Boolean(
        string="Dispatch Cost Estimated",
        groups="equipment_operations_management.group_dispatcher",
    )
    _dispatch_cost_positive = models.Constraint(
        "CHECK(dispatch_hour_cost >= 0)", "Estimated dispatch cost cannot be negative."
    )


class Order(models.Model):
    _inherit = "equipment.operation.order"

    required_operating_capacity = fields.Float()
    dispatch_preference = fields.Selection(
        [("capacity", "Closest Capacity Fit"), ("cost", "Lowest Estimated Cost")],
        default="capacity",
        required=True,
    )
    _capacity_positive = models.Constraint(
        "CHECK(required_operating_capacity >= 0)",
        "Required operating capacity cannot be negative.",
    )

    def action_suggest_equipment(self):
        self.ensure_one()
        original = super().action_suggest_equipment()
        candidates = self.env["maintenance.equipment"].search(
            original["domain"]
            + [("operating_capacity", ">=", self.required_operating_capacity)]
        )

        def key(equipment):
            capacity = equipment.operating_capacity - self.required_operating_capacity
            cost = (
                equipment.dispatch_hour_cost
                if equipment.dispatch_cost_known
                else float("inf")
            )
            return (
                (cost, capacity, equipment.id)
                if self.dispatch_preference == "cost"
                else (capacity, cost, equipment.id)
            )

        ranked = sorted(self._filter_dispatch_candidates(candidates), key=key)
        rows = self.env["equipment.operation.recommendation"].create(
            [
                {"order_id": self.id, "equipment_id": equipment.id, "rank": index + 1}
                for index, equipment in enumerate(ranked)
            ]
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Ranked Equipment Suggestions"),
            "res_model": "equipment.operation.recommendation",
            "view_mode": "list",
            "target": "new",
            "domain": [("id", "in", rows.ids)],
        }

    def _filter_dispatch_candidates(self, candidates):
        return candidates


class Recommendation(models.TransientModel):
    _name = "equipment.operation.recommendation"
    _description = "Ranked Available Equipment Suggestion"
    _order = "rank, id"

    rank = fields.Integer()
    order_id = fields.Many2one("equipment.operation.order", required=True)
    equipment_id = fields.Many2one("maintenance.equipment", required=True)
    capacity = fields.Float(related="equipment_id.operating_capacity")
    estimated_cost = fields.Float(related="equipment_id.dispatch_hour_cost")
    cost_known = fields.Boolean(related="equipment_id.dispatch_cost_known")
    currency_id = fields.Many2one(related="equipment_id.company_id.currency_id")
    location_id = fields.Many2one(related="equipment_id.operation_location_id")
