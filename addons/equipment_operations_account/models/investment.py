import hashlib
import json
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class LedgerAllocation(models.AbstractModel):
    _name = "equipment.operation.ledger.allocation"
    _inherit = "equipment.operation.document"
    _description = "Controlled Equipment Capital and Cash Allocation"

    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    source_line_id = fields.Many2one(
        "account.move.line", required=True, check_company=True, ondelete="restrict"
    )
    source_share = fields.Float(required=True, default=1, digits=False)
    currency_id = fields.Many2one(related="company_id.currency_id", store=True)
    date = fields.Date(related="source_line_id.date", store=True)
    amount = fields.Monetary(compute="_compute_amount", store=True)
    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("reversed", "Reversed")],
        required=True,
        default="draft",
        readonly=True,
        tracking=True,
    )
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    reversal_reason = fields.Text()
    approval_key = fields.Char(compute="_compute_key", store=True)
    _share = models.Constraint(
        "CHECK(source_share > 0 AND source_share <= 1)",
        "Ledger allocation share must be between zero and one.",
    )
    _key = models.Constraint(
        "UNIQUE(approval_key)",
        "This source is already allocated to this equipment and purpose.",
    )

    @api.depends(
        "source_line_id.balance",
        "source_line_id.parent_state",
        "source_line_id.account_id.account_type",
        "source_share",
        "currency_id",
    )
    def _compute_amount(self):
        for record in self:
            record.amount = (
                record.currency_id.round(
                    record.source_line_id.balance * record.source_share
                )
                if record.source_line_id.parent_state == "posted"
                and record.source_line_id.account_id.account_type
                in record._allowed_account_types()
                else 0
            )

    @api.depends("equipment_id", "source_line_id", "state")
    def _compute_key(self):
        for record in self:
            purpose = record.purpose if "purpose" in record._fields else "capital"
            record.approval_key = (
                f"{record.source_line_id.id}:{record.equipment_id.id}:{purpose}"
                if record.state == "approved"
                else False
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(
            set(vals) & {"amount", "approval_key", "approved_by_id"} for vals in values
        ):
            raise AccessError(
                _("Ledger amounts and approval evidence are controlled by the server.")
            )
        return values

    @api.constrains("equipment_id", "location_id", "source_line_id")
    def _check_source(self):
        for record in self:
            if record.location_id != record.equipment_id.operation_location_id:
                raise ValidationError(
                    _("Ledger allocation site must match its equipment.")
                )
            if (
                record.source_line_id.equipment_operation_equipment_id
                and record.source_line_id.equipment_operation_equipment_id
                != record.equipment_id
            ):
                raise ValidationError(
                    _("Respect the equipment dimension of the source journal line.")
                )

    def write(self, vals):
        if set(vals) & {"amount", "approval_key", "approved_by_id"}:
            raise AccessError(
                _("Ledger amounts and approval evidence are controlled by the server.")
            )
        if set(vals) == {"reversal_reason"} and all(
            record.state == "approved" for record in self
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
                _("Only equipment cost accountants may approve ledger allocations.")
            )

    def _allowed_account_types(self):
        return (
            {"asset_cash"}
            if self._name == "equipment.operation.cashflow"
            else {"asset_fixed", "asset_non_current"}
        )

    def action_approve(self):
        self._require_finance()
        self._lock()
        self.source_line_id._lock_equipment_allocation()
        for record in self:
            source = record.source_line_id
            if record.state != "draft" or record.create_uid == self.env.user:
                raise UserError(
                    _("Ledger allocations require independent financial approval.")
                )
            if (
                source.parent_state != "posted"
                or source.account_id.account_type not in record._allowed_account_types()
                or not source.balance
            ):
                raise ValidationError(
                    _(
                        "Use a nonzero posted journal line of the required capital or cash account type."
                    )
                )
            if record._name == "equipment.operation.investment" and source.balance <= 0:
                raise ValidationError(
                    _(
                        "Capital investment requires a positive posted asset acquisition amount."
                    )
                )
            existing = record.sudo().search(
                [("source_line_id", "=", source.id), ("state", "=", "approved")]
            )
            if (
                sum(existing.mapped("source_share")) + record.source_share
                > 1.000000000001
                or abs(sum(existing.mapped("amount")) + record.amount)
                > abs(source.balance) + record.currency_id.rounding / 2
            ):
                raise ValidationError(
                    _("Ledger allocations would exceed the posted source amount.")
                )
            record._workflow_write(
                {"state": "approved", "approved_by_id": self.env.uid}
            )
        return True

    def action_reverse(self):
        self._require_finance()
        self._lock()
        self.source_line_id._lock_equipment_allocation()
        if any(
            record.state != "approved" or not record.reversal_reason for record in self
        ):
            raise UserError(
                _("Record a reason before reversing an approved ledger allocation.")
            )
        return self._workflow_write({"state": "reversed"})


class Investment(models.Model):
    _name = "equipment.operation.investment"
    _inherit = "equipment.operation.ledger.allocation"
    _description = "Posted Equipment Capital Investment"


class CashFlow(models.Model):
    _name = "equipment.operation.cashflow"
    _inherit = "equipment.operation.ledger.allocation"
    _description = "Posted Equipment Cash Flow Allocation"

    purpose = fields.Selection(
        [
            ("operating", "Operating"),
            ("investing", "Investing"),
            ("financing", "Financing"),
        ],
        default="operating",
        required=True,
    )

    @api.depends("equipment_id", "source_line_id", "state", "purpose")
    def _compute_key(self):
        return super()._compute_key()


class CostCoverage(models.Model):
    _name = "equipment.operation.cost.review"
    _inherit = "equipment.operation.document"
    _description = "Independent Equipment Financial Coverage Review"
    location_id = fields.Many2one(
        "equipment.operation.location",
        required=False,
        check_company=True,
        ondelete="restrict",
        tracking=True,
    )

    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)
    completeness_attested = fields.Boolean(
        string="Complete Cost, Capital and Cash Coverage Reviewed"
    )
    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Certified Snapshot")],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    evidence_signature = fields.Char(readonly=True, copy=False)
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    _period = models.Constraint(
        "CHECK(date_to >= date_from)",
        "Financial review end must not precede its start.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(set(vals) & {"evidence_signature", "approved_by_id"} for vals in values):
            raise AccessError(_("Financial coverage evidence is server-controlled."))
        return values

    def write(self, vals):
        if set(vals) & {"evidence_signature", "approved_by_id"}:
            raise AccessError(_("Financial coverage evidence is server-controlled."))
        return super().write(vals)

    def _dashboard(self):
        self.ensure_one()
        return self.env["equipment.operation.dashboard"].create(
            {
                "company_id": self.company_id.id,
                "location_id": self.location_id.id,
                "equipment_id": self.equipment_id.id,
                "date_from": self.date_from,
                "date_to": self.date_to,
            }
        )

    def action_approve(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_account.group_finance"
        ):
            raise AccessError(
                _("Financial coverage review requires the cost accountant role.")
            )
        self._lock()
        self.equipment_id._lock()
        for review in self:
            if (
                not review.location_id
                and not self.env.su
                and self.env.user.sudo().equipment_location_ids
            ):
                raise AccessError(
                    _(
                        "A review across all sites requires company-wide equipment visibility."
                    )
                )
            if (
                review.state != "draft"
                or not review.completeness_attested
                or review.create_uid == self.env.user
            ):
                raise UserError(
                    _(
                        "Attest complete financial coverage and obtain independent approval."
                    )
                )
            dashboard = review._dashboard()
            for source in dashboard._tagged_financial_sources():
                if source.account_id.account_type in (
                    "expense",
                    "expense_direct_cost",
                    "expense_depreciation",
                ):
                    allocations = self.env["equipment.operation.cost"].search(
                        [
                            ("equipment_id", "=", review.equipment_id.id),
                            ("source_line_id", "=", source.id),
                            ("state", "=", "approved"),
                            ("basis", "=", "actual"),
                        ]
                    )
                    total = sum(allocations.mapped("actual_amount"))
                elif source.account_id.account_type == "asset_cash":
                    total = sum(
                        self.env["equipment.operation.cashflow"]
                        .search(
                            [
                                ("equipment_id", "=", review.equipment_id.id),
                                ("source_line_id", "=", source.id),
                                ("state", "=", "approved"),
                            ]
                        )
                        .mapped("amount")
                    )
                else:
                    total = sum(
                        self.env["equipment.operation.investment"]
                        .search(
                            [
                                ("equipment_id", "=", review.equipment_id.id),
                                ("source_line_id", "=", source.id),
                                ("state", "=", "approved"),
                            ]
                        )
                        .mapped("amount")
                    )
                if not review.company_id.currency_id.is_zero(source.balance - total):
                    raise UserError(
                        _(
                            "Complete the allocation of tagged posted financial sources before certification."
                        )
                    )
            review._workflow_write(
                {
                    "state": "approved",
                    "approved_by_id": self.env.uid,
                    "evidence_signature": dashboard._financial_signature(),
                }
            )
        return True


class FinancialDashboard(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    variable_cost = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    fixed_cost = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    contribution = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    gross_profit = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    capital_invested = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    operating_cashflow = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    financial_coverage_current = fields.Boolean(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    roi_defined = fields.Boolean(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    roi_percent = fields.Float(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    payback_defined = fields.Boolean(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    annualized_cash_payback_years = fields.Float(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    break_even_defined = fields.Boolean(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )
    break_even_revenue = fields.Monetary(
        compute="_compute_advanced_finance",
        groups="equipment_operations_account.group_finance_viewer",
    )

    @api.depends(
        "company_id",
        "location_id",
        "equipment_id",
        "date_from",
        "date_to",
        "posted_external_revenue",
        "allocated_posted_cost",
    )
    def _compute_advanced_finance(self):
        permitted = self.env.su or self.env.user.has_group(
            "equipment_operations_account.group_finance_viewer"
        )
        for dashboard in self:
            costs = (
                self.env["equipment.operation.cost"].search(dashboard._cost_domain())
                if permitted
                else self.env["equipment.operation.cost"]
            )
            variable = sum(
                costs.filtered(lambda cost: cost.cost_behavior == "variable").mapped(
                    "actual_amount"
                )
            )
            fixed = sum(
                costs.filtered(lambda cost: cost.cost_behavior == "fixed").mapped(
                    "actual_amount"
                )
            )
            direct = sum(
                costs.filtered(lambda cost: cost.allocation_nature == "direct").mapped(
                    "actual_amount"
                )
            )
            capital = (
                self.env["equipment.operation.investment"].search(
                    dashboard._ledger_scope(period=False)
                )
                if permitted
                else self.env["equipment.operation.investment"]
            )
            cash = (
                self.env["equipment.operation.cashflow"].search(
                    dashboard._ledger_scope() + [("purpose", "=", "operating")]
                )
                if permitted
                else self.env["equipment.operation.cashflow"]
            )
            dashboard.variable_cost = variable
            dashboard.fixed_cost = fixed
            dashboard.contribution = (
                dashboard.posted_external_revenue - variable if permitted else 0
            )
            dashboard.gross_profit = (
                dashboard.posted_external_revenue - direct if permitted else 0
            )
            dashboard.capital_invested = sum(capital.mapped("amount"))
            dashboard.operating_cashflow = sum(cash.mapped("amount"))
            certified = False
            if permitted and dashboard.equipment_id:
                reviews = self.env["equipment.operation.cost.review"].search(
                    [
                        ("company_id", "=", dashboard.company_id.id),
                        (
                            "location_id",
                            "=",
                            dashboard.location_id.id,
                        ),
                        ("equipment_id", "=", dashboard.equipment_id.id),
                        ("date_from", "=", dashboard.date_from),
                        ("date_to", "=", dashboard.date_to),
                        ("state", "=", "approved"),
                    ]
                )
                signature = dashboard._financial_signature()
                certified = any(
                    review.evidence_signature == signature for review in reviews
                )
            dashboard.financial_coverage_current = certified
            dashboard.roi_defined = (
                certified
                and dashboard.capital_invested > 0
                and dashboard.posted_external_revenue > 0
            )
            dashboard.roi_percent = (
                dashboard.allocated_result / dashboard.capital_invested * 100
                if dashboard.roi_defined
                else 0
            )
            dashboard.payback_defined = (
                certified
                and dashboard.capital_invested > 0
                and dashboard.operating_cashflow > 0
            )
            days = (dashboard.date_to - dashboard.date_from).days + 1
            dashboard.annualized_cash_payback_years = (
                dashboard.capital_invested / dashboard.operating_cashflow * days / 365
                if dashboard.payback_defined
                else 0
            )
            dashboard.break_even_defined = (
                certified
                and dashboard.posted_external_revenue > 0
                and dashboard.contribution > 0
                and fixed >= 0
            )
            dashboard.break_even_revenue = (
                fixed / (dashboard.contribution / dashboard.posted_external_revenue)
                if dashboard.break_even_defined
                else 0
            )

    def action_open_capital_sources(self):
        self.ensure_one()
        self.check_access("read")
        self.env["equipment.operation.investment"].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Approved Posted Capital"),
            "res_model": "equipment.operation.investment",
            "view_mode": "list,form",
            "domain": self._ledger_scope(period=False),
        }

    def _ledger_scope(self, period=True):
        self.ensure_one()
        domain = [
            ("company_id", "=", self.company_id.id),
            ("state", "=", "approved"),
            ("source_line_id.parent_state", "=", "posted"),
            ("date", "<=", self.date_to),
        ]
        if period:
            domain.append(("date", ">=", self.date_from))
        if self.equipment_id:
            domain.append(("equipment_id", "=", self.equipment_id.id))
        if self.location_id:
            domain.append(("location_id", "child_of", self.location_id.id))
        return domain

    def _tagged_financial_sources(self):
        self.ensure_one()
        if not self.equipment_id:
            return self.env["account.move.line"]
        common = [
            ("company_id", "=", self.company_id.id),
            ("parent_state", "=", "posted"),
            ("equipment_operation_equipment_id", "=", self.equipment_id.id),
            ("date", "<=", self.date_to),
        ]
        period = [
            ("date", ">=", self.date_from),
            (
                "account_id.account_type",
                "in",
                [
                    "expense",
                    "expense_direct_cost",
                    "expense_depreciation",
                    "asset_cash",
                ],
            ),
        ]
        capital = [
            ("account_id.account_type", "in", ["asset_fixed", "asset_non_current"]),
            ("balance", ">", 0),
        ]
        return self.env["account.move.line"].search(common + period) | self.env[
            "account.move.line"
        ].search(common + capital)

    def _financial_signature(self):
        self.ensure_one()
        costs = self.env["equipment.operation.cost"].search(self._cost_domain())
        capital = self.env["equipment.operation.investment"].search(
            self._ledger_scope(period=False)
        )
        cash = self.env["equipment.operation.cashflow"].search(self._ledger_scope())
        revenue = self.env["account.move.line"].search(self._revenue_domain())
        sources = (
            costs.source_line_id
            | capital.source_line_id
            | cash.source_line_id
            | revenue
            | self._tagged_financial_sources()
        )
        payload = {
            "scope": [
                self.company_id.id,
                self.company_id.currency_id.id,
                self.location_id.id,
                self.equipment_id.id,
                str(self.date_from),
                str(self.date_to),
            ],
            "costs": [
                (r.id, r.actual_amount, r.cost_behavior, r.allocation_nature)
                for r in costs.sorted("id")
            ],
            "capital": [(r.id, r.amount) for r in capital.sorted("id")],
            "cash": [(r.id, r.amount, r.purpose) for r in cash.sorted("id")],
            "sources": [
                (
                    r.id,
                    str(r.date),
                    r.balance,
                    r.parent_state,
                    r.account_id.id,
                    r.account_id.account_type,
                    r.equipment_operation_equipment_id.id,
                    r.equipment_operation_order_id.id,
                )
                for r in sources.sorted("id")
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
