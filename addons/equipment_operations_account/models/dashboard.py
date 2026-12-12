from odoo import api, fields, models, _


class EquipmentFinancialDashboard(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    currency_id = fields.Many2one(related="company_id.currency_id")
    posted_external_revenue = fields.Monetary(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )
    allocated_posted_cost = fields.Monetary(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )
    allocated_result = fields.Monetary(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )
    cost_per_operating_hour = fields.Monetary(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )
    cost_per_hour_defined = fields.Boolean(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )
    allocated_margin = fields.Float(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )
    margin_defined = fields.Boolean(
        compute="_compute_financial",
        groups="equipment_operations_account.group_finance_viewer",
    )

    def _cost_domain(self):
        self.ensure_one()
        domain = self._period_domain()
        domain = [
            (("source_line_id.date" if key == "date" else key), operator, value)
            for key, operator, value in domain
        ]
        return domain + [
            ("state", "=", "approved"),
            ("basis", "=", "actual"),
            ("source_line_id.parent_state", "=", "posted"),
            (
                "source_line_id.account_id.account_type",
                "in",
                ["expense", "expense_depreciation", "expense_direct_cost"],
            ),
        ]

    def _revenue_domain(self):
        self.ensure_one()
        domain = [
            ("company_id", "=", self.company_id.id),
            ("date", ">=", self.date_from),
            ("date", "<=", self.date_to),
            ("parent_state", "=", "posted"),
            ("move_id.move_type", "in", ["out_invoice", "out_refund"]),
            ("account_id.account_type", "in", ["income", "income_other"]),
            ("equipment_operation_equipment_id", "!=", False),
            ("equipment_revenue_kind", "=", "service"),
        ]
        sites = self.env.user.sudo().equipment_location_ids.ids
        if sites:
            domain.append(
                ("equipment_operation_order_id.location_id", "child_of", sites)
            )
        if self.location_id:
            domain.append(
                (
                    "equipment_operation_order_id.location_id",
                    "child_of",
                    self.location_id.id,
                )
            )
        if self.equipment_id:
            domain.append(
                ("equipment_operation_equipment_id", "=", self.equipment_id.id)
            )
        return domain

    @api.depends(
        "company_id",
        "location_id",
        "equipment_id",
        "date_from",
        "date_to",
        "operating_hours",
    )
    def _compute_financial(self):
        permitted = self.env.su or self.env.user.has_group(
            "equipment_operations_account.group_finance_viewer"
        )
        for dashboard in self:
            cost = revenue = 0
            if permitted:
                cost = (
                    self.env["equipment.operation.cost"]._read_group(
                        dashboard._cost_domain(), [], ["actual_amount:sum"]
                    )[0][0]
                    or 0
                )
                domain = dashboard._revenue_domain()
                revenue = -(
                    self.env["account.move.line"]._read_group(
                        domain, [], ["balance:sum"]
                    )[0][0]
                    or 0
                )
            dashboard.posted_external_revenue = revenue
            dashboard.allocated_posted_cost = cost
            dashboard.allocated_result = revenue - cost
            dashboard.cost_per_hour_defined = dashboard.operating_hours > 0
            dashboard.cost_per_operating_hour = (
                cost / dashboard.operating_hours
                if dashboard.cost_per_hour_defined
                else 0
            )
            dashboard.margin_defined = revenue > 0
            dashboard.allocated_margin = (
                (revenue - cost) / revenue * 100 if dashboard.margin_defined else 0
            )

    def action_open_posted_costs(self):
        self.ensure_one()
        self.check_access("read")
        self.env["equipment.operation.cost"].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Approved Posted Cost Allocations"),
            "res_model": "equipment.operation.cost",
            "view_mode": "list,form,pivot",
            "domain": self._cost_domain(),
        }


class EquipmentCostPerspective(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    perspective = fields.Selection(selection_add=[("cost", "Cost Accounting")], ondelete={"cost": "set default"})
