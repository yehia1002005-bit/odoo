from odoo import api, fields, models, _
from odoo.exceptions import AccessError


class CommercialDashboard(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    unbilled_log_count = fields.Integer(
        compute="_compute_commercial_queue",
        groups="equipment_operations_commercial.group_commercial",
    )
    due_rental_count = fields.Integer(
        compute="_compute_commercial_queue",
        groups="equipment_operations_commercial.group_commercial",
    )

    def _unbilled_domain(self):
        return self._log_period_domain() + [
            ("state", "=", "approved"),
            ("order_id.request_id.customer_id", "!=", False),
            ("sale_line_ids", "=", False),
        ]

    def _rental_due_domain(self):
        domain = [
            ("company_id", "=", self.company_id.id),
            ("state", "=", "active"),
            ("end", "<=", fields.Datetime.now()),
        ]
        if self.equipment_id:
            domain.append(("equipment_id", "=", self.equipment_id.id))
        if self.location_id:
            domain.append(("location_id", "child_of", self.location_id.id))
        return domain

    @api.depends(
        "company_id",
        "location_id",
        "equipment_id",
        "date_from",
        "date_to",
        "operator_id",
        "customer_id",
    )
    def _compute_commercial_queue(self):
        for dashboard in self:
            dashboard.unbilled_log_count = self.env[
                "equipment.operation.log"
            ].search_count(dashboard._unbilled_domain())
            dashboard.due_rental_count = self.env[
                "equipment.operation.rental"
            ].search_count(dashboard._rental_due_domain())

    def action_open_unbilled_logs(self):
        self.ensure_one()
        self.check_access("read")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_commercial.group_commercial"
        ):
            raise AccessError(_("Commercial authorization is required."))
        self.env["equipment.operation.log"].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Approved Services Awaiting Quotation"),
            "res_model": "equipment.operation.log",
            "view_mode": "list,form",
            "domain": self._unbilled_domain(),
        }

    def action_open_due_rentals(self):
        self.ensure_one()
        self.check_access("read")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_commercial.group_commercial"
        ):
            raise AccessError(_("Commercial authorization is required."))
        self.env["equipment.operation.rental"].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Rental Contracts Due for Settlement"),
            "res_model": "equipment.operation.rental",
            "view_mode": "list,form",
            "domain": self._rental_due_domain(),
        }
