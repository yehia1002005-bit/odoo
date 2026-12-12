from decimal import Decimal, ROUND_FLOOR
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

_DISTRIBUTION_TOKEN = object()


class AllocationRule(models.Model):
    _name = "equipment.operation.cost.rule"
    _inherit = ["equipment.operation.mixin", "mail.thread"]
    _description = "Equipment Posted Cost Distribution Rule"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    location_id = fields.Many2one("equipment.operation.location", check_company=True)
    category_id = fields.Many2one("maintenance.equipment.category", check_company=True)
    driver = fields.Selection(
        [
            ("operating", "Approved Operating Hours"),
            ("productive", "Approved Productive Hours"),
            ("operations", "Distinct Approved Work Orders"),
            ("capacity", "Approved Available Capacity Hours"),
            ("equal", "Equal Equipment Shares"),
        ],
        required=True,
        default="operating",
        tracking=True,
    )
    kind = fields.Selection(
        [
            ("overhead", "Allocated Overhead"),
            ("depreciation", "Depreciation"),
            ("insurance", "Insurance"),
            ("labor", "Labor"),
            ("other", "Other"),
        ],
        default="overhead",
        required=True,
    )
    cost_behavior = fields.Selection(
        [("variable", "Variable"), ("fixed", "Fixed")], required=True, default="fixed"
    )


class CostDistribution(models.Model):
    _name = "equipment.operation.cost.distribution"
    _inherit = "equipment.operation.document"
    _description = "Posted Expense Distribution Batch"

    rule_id = fields.Many2one(
        "equipment.operation.cost.rule",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    source_line_id = fields.Many2one(
        "account.move.line", required=True, check_company=True, ondelete="restrict"
    )
    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)
    source_share = fields.Float(default=1, required=True, digits=False)
    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Distributed"), ("reversed", "Reversed")],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    cost_ids = fields.One2many(
        "equipment.operation.cost", "distribution_id", readonly=True
    )
    driver_snapshot = fields.Json(readonly=True, copy=False)
    reversal_reason = fields.Text()
    _period = models.Constraint(
        "CHECK(date_to >= date_from AND source_share > 0 AND source_share <= 1)",
        "Use a valid period and a source share between zero and one.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(set(vals) & {"cost_ids", "driver_snapshot"} for vals in values):
            raise AccessError(_("Distribution results are server-controlled."))
        return values

    def write(self, vals):
        if set(vals) & {"cost_ids", "driver_snapshot"}:
            raise AccessError(_("Distribution results are server-controlled."))
        if set(vals) == {"reversal_reason"} and all(
            batch.state == "approved" for batch in self
        ):
            self._require_finance()
            return self._workflow_write(vals)
        return super().write(vals)

    def _require_finance(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_account.group_finance"
        ):
            raise AccessError(
                _("Only equipment cost accountants may distribute posted expenses.")
            )

    def _weights(self):
        self.ensure_one()
        rule = self.rule_id
        domain = [
            ("company_id", "=", self.company_id.id),
            ("operation_enabled", "=", True),
        ]
        if rule.location_id:
            domain.append(("operation_location_id", "=", rule.location_id.id))
        if rule.category_id:
            domain.append(("category_id", "=", rule.category_id.id))
        equipment = (
            self.env["maintenance.equipment"]
            .with_context(active_test=rule.driver == "equal")
            .search(domain)
        )
        if rule.driver == "equal":
            return {asset.id: 1 for asset in equipment}
        source = self.env[
            "equipment.operation.capacity"
            if rule.driver == "capacity"
            else "equipment.operation.log"
        ]
        domain = [
            ("company_id", "=", self.company_id.id),
            ("equipment_id", "in", equipment.ids),
            ("date", ">=", self.date_from),
            ("date", "<=", self.date_to),
            ("state", "=", "approved"),
        ]
        aggregate = {
            "capacity": "available_hours:sum",
            "operating": "operating_hours:sum",
            "productive": "productive_hours:sum",
            "operations": "order_id:count_distinct",
        }[rule.driver]
        return {
            asset.id: amount
            for asset, amount in source._read_group(
                domain, ["equipment_id"], [aggregate]
            )
            if amount and amount > 0
        }

    def action_distribute(self):
        self.ensure_one()
        self._require_finance()
        self._lock()
        if self.state == "approved":
            return self._open_costs()
        if self.state != "draft" or not self.rule_id.active:
            raise UserError(_("Distribute a draft batch using an active rule."))
        if self.rule_id.location_id and self.rule_id.location_id != self.location_id:
            raise ValidationError(
                _("The distribution site must match its rule's site.")
            )
        if (
            not self.rule_id.location_id
            and not self.env.su
            and self.env.user.sudo().equipment_location_ids
        ):
            raise AccessError(
                _(
                    "A company-wide allocation rule requires company-wide equipment visibility."
                )
            )
        source = self.source_line_id
        source._lock_equipment_allocation()
        if (
            source.parent_state != "posted"
            or source.account_id.account_type
            not in ("expense", "expense_depreciation", "expense_direct_cost")
            or not source.balance
        ):
            raise ValidationError(
                _("Distribution requires a nonzero posted expense journal line.")
            )
        allocated = (
            self.env["equipment.operation.cost"]
            .sudo()
            .search([("source_line_id", "=", source.id), ("state", "=", "approved")])
        )
        if (
            sum(allocated.mapped("allocation_ratio")) + self.source_share
            > 1.000000000001
        ):
            raise ValidationError(
                _(
                    "This distribution would exceed the source expense's remaining share."
                )
            )
        weights = self._weights()
        if not weights:
            raise UserError(
                _("No positive approved allocation drivers exist for this period.")
            )
        currency = self.company_id.currency_id
        target = currency.round(abs(source.balance) * self.source_share)
        if not target:
            raise UserError(
                _("The allocation amount is below the currency rounding unit.")
            )
        quantum = Decimal(str(currency.rounding))
        units = int((Decimal(str(target)) / quantum).to_integral_value())
        total = sum(Decimal(str(weight)) for weight in weights.values())
        exact = {
            key: Decimal(units) * Decimal(str(weight)) / total
            for key, weight in weights.items()
        }
        shares = {
            key: int(value.to_integral_value(rounding=ROUND_FLOOR))
            for key, value in exact.items()
        }
        remainder = units - sum(shares.values())
        for key in sorted(exact, key=lambda key: (-(exact[key] - shares[key]), key))[
            :remainder
        ]:
            shares[key] += 1
        Cost = self.env["equipment.operation.cost"].with_context(
            _equipment_distribution_token=_DISTRIBUTION_TOKEN
        )
        for asset_id, share in sorted(shares.items()):
            if not share:
                continue
            asset = self.env["maintenance.equipment"].browse(asset_id)
            amount = float(quantum * share)
            cost = Cost.create(
                {
                    "company_id": self.company_id.id,
                    "location_id": asset.operation_location_id.id,
                    "equipment_id": asset.id,
                    "basis": "actual",
                    "kind": self.rule_id.kind,
                    "source_line_id": source.id,
                    "allocation_ratio": amount / abs(source.balance),
                    "cost_behavior": self.rule_id.cost_behavior,
                    "allocation_nature": "indirect",
                    "analytic_distribution": source.analytic_distribution,
                    "distribution_id": self.id,
                }
            )
            cost.action_approve()
        if not currency.is_zero(
            abs(sum(self.cost_ids.mapped("actual_amount"))) - target
        ):
            raise ValidationError(
                _(
                    "Allocated currency amounts do not reconcile to the posted source share."
                )
            )
        self._workflow_write(
            {
                "state": "approved",
                "driver_snapshot": {
                    str(key): {"weight": weights[key], "currency_units": shares[key]}
                    for key in sorted(weights)
                },
            }
        )
        return self._open_costs()

    def _open_costs(self):
        return {
            "type": "ir.actions.act_window",
            "name": _("Distributed Posted Costs"),
            "res_model": "equipment.operation.cost",
            "view_mode": "list,form",
            "domain": [("distribution_id", "=", self.id)],
        }

    def action_reverse(self):
        self._require_finance()
        self._lock()
        for batch in self:
            if batch.state != "approved" or not batch.reversal_reason:
                raise UserError(
                    _("Record a reason before reversing a distributed batch.")
                )
            for cost in batch.cost_ids.filtered(
                lambda record: record.state == "approved"
            ):
                cost.reversal_reason = batch.reversal_reason
                cost.action_reverse()
            batch._workflow_write({"state": "reversed"})
        return True


class Cost(models.Model):
    _inherit = "equipment.operation.cost"

    allocation_ratio = fields.Float(required=True, default=1, digits=False)
    distribution_id = fields.Many2one(
        "equipment.operation.cost.distribution",
        check_company=True,
        ondelete="restrict",
        readonly=True,
        copy=False,
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if (
            any(vals.get("distribution_id") for vals in values)
            and self.env.context.get("_equipment_distribution_token")
            is not _DISTRIBUTION_TOKEN
        ):
            raise AccessError(
                _("Distribution membership is assigned only by its batch action.")
            )
        return values

    def write(self, vals):
        if "distribution_id" in vals:
            raise AccessError(_("Distribution membership is immutable."))
        return super().write(vals)
