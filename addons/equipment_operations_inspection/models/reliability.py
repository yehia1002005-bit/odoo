from odoo import api, fields, models, _


class ReliabilityDashboard(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    failure_count = fields.Integer(compute="_compute_reliability")
    completed_repair_count = fields.Integer(compute="_compute_reliability")
    recorded_repair_hours = fields.Float(compute="_compute_reliability")
    mtbf_hours = fields.Float(compute="_compute_reliability")
    mttr_hours = fields.Float(compute="_compute_reliability")
    mtbf_defined = fields.Boolean(compute="_compute_reliability")
    mttr_defined = fields.Boolean(compute="_compute_reliability")

    def _reliability_domain(self, repairs=False):
        self.ensure_one()
        domain = [
            ("company_id", "=", self.company_id.id),
            ("state", "=", "approved"),
            ("reason", "=", "technical"),
            ("equipment_id.operation_enabled", "=", True),
            ("equipment_id.active", "=", True),
        ]
        date = "repair_date" if repairs else "date"
        domain += [(date, ">=", self.date_from), (date, "<=", self.date_to)]
        if repairs:
            domain.append(("repair_end", "!=", False))
        if self.location_id:
            domain.append(("location_id", "child_of", self.location_id.id))
        if self.equipment_id:
            domain.append(("equipment_id", "=", self.equipment_id.id))
        return domain

    @api.depends(
        "company_id",
        "location_id",
        "equipment_id",
        "date_from",
        "date_to",
        "operating_hours",
    )
    def _compute_reliability(self):
        Case = self.env["equipment.operation.downtime"]
        for dashboard in self:
            dashboard.failure_count = Case.search_count(dashboard._reliability_domain())
            repairs = Case._read_group(
                dashboard._reliability_domain(repairs=True),
                [],
                ["__count", "repair_hours:sum"],
            )[0]
            dashboard.completed_repair_count = repairs[0]
            dashboard.recorded_repair_hours = repairs[1] or 0
            dashboard.mtbf_defined = (
                dashboard.failure_count > 0 and dashboard.operating_hours > 0
            )
            dashboard.mttr_defined = dashboard.completed_repair_count > 0
            dashboard.mtbf_hours = (
                dashboard.operating_hours / dashboard.failure_count
                if dashboard.mtbf_defined
                else 0
            )
            dashboard.mttr_hours = (
                dashboard.recorded_repair_hours / dashboard.completed_repair_count
                if dashboard.mttr_defined
                else 0
            )

    def action_open_failures(self):
        self.ensure_one()
        self.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Approved Failure Evidence"),
            "res_model": "equipment.operation.downtime",
            "view_mode": "list,form",
            "domain": self._reliability_domain(),
        }
