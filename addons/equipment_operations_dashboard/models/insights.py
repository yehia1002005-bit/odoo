from datetime import datetime, time, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class EquipmentOperationalInsights(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    perspective = fields.Selection(
        [
            ("executive", "Executive Overview"),
            ("dispatch", "Dispatch Center"),
            ("operations", "Operations Management"),
            ("equipment", "Equipment Management"),
            ("maintenance", "Maintenance"),
            ("yard", "Warehouses and Yards"),
            ("fuel", "Fuel and Energy"),
            ("finance", "Finance"),
            ("operators", "Operator Performance"),
            ("commercial", "Rental and Customer Services"),
        ],
        required=True,
        default="executive",
    )
    operator_id = fields.Many2one("res.users", check_company=True)
    customer_id = fields.Many2one("res.partner", check_company=True)
    activity_scope_filtered = fields.Boolean(compute="_compute_activity_scope")
    productivity_rows = fields.Json(compute="_compute_insights")
    pending_request_count = fields.Integer(compute="_compute_insights")
    unallocated_request_count = fields.Integer(compute="_compute_insights")
    active_order_count = fields.Integer(compute="_compute_insights")
    overdue_order_count = fields.Integer(compute="_compute_insights")
    request_cohort_count = fields.Integer(compute="_compute_insights")
    request_completion = fields.Float(compute="_compute_insights")
    completion_defined = fields.Boolean(compute="_compute_insights")
    response_hours = fields.Float(compute="_compute_insights")
    response_defined = fields.Boolean(compute="_compute_insights")
    completed_order_count = fields.Integer(compute="_compute_insights")
    schedule_adherence = fields.Float(compute="_compute_insights")
    adherence_defined = fields.Boolean(compute="_compute_insights")

    def _request_filters(self):
        self.ensure_one()
        result = []
        if self.customer_id:
            result.append(("customer_id", "=", self.customer_id.id))
        return result

    def _has_activity_filter(self):
        return bool(self.operator_id or self.customer_id)

    @api.depends("operator_id", "customer_id")
    def _compute_activity_scope(self):
        for dashboard in self:
            dashboard.activity_scope_filtered = dashboard._has_activity_filter()

    def _log_period_domain(self):
        domain = super()._period_domain()
        if self.operator_id:
            domain.append(("operator_id", "=", self.operator_id.id))
        domain.extend(
            ("order_id.request_id." + key, op, value)
            for key, op, value in self._request_filters()
        )
        return domain

    def _capacity_period_domain(self):
        # Capacity is an equipment calendar, not an operator/customer activity.
        return super()._period_domain()

    def _request_domain(self, cohort=False):
        self.ensure_one()
        domain = [("company_id", "=", self.company_id.id)] + self._request_filters()
        if self.location_id:
            domain.append(("location_id", "child_of", self.location_id.id))
        if self.equipment_id:
            domain.append(
                ("order_ids.assignment_ids.equipment_id", "=", self.equipment_id.id)
            )
        if self.operator_id:
            domain.append(
                ("order_ids.assignment_ids.operator_id", "=", self.operator_id.id)
            )
        if cohort:
            domain += [
                ("request_date", ">=", datetime.combine(self.date_from, time.min)),
                (
                    "request_date",
                    "<",
                    datetime.combine(self.date_to + timedelta(days=1), time.min),
                ),
            ]
        return domain

    def _order_domain(self, cohort=False):
        self.ensure_one()
        domain = [("company_id", "=", self.company_id.id)]
        domain.extend(
            ("request_id." + key, op, value)
            for key, op, value in self._request_filters()
        )
        if self.location_id:
            domain.append(("location_id", "child_of", self.location_id.id))
        if self.equipment_id:
            domain.append(("assignment_ids.equipment_id", "=", self.equipment_id.id))
        if self.operator_id:
            domain.append(("assignment_ids.operator_id", "=", self.operator_id.id))
        if cohort:
            domain += [
                ("planned_start", ">=", datetime.combine(self.date_from, time.min)),
                (
                    "planned_start",
                    "<",
                    datetime.combine(self.date_to + timedelta(days=1), time.min),
                ),
            ]
        return domain

    @api.depends(
        "company_id",
        "location_id",
        "equipment_id",
        "operator_id",
        "customer_id",
        "date_from",
        "date_to",
    )
    def _compute_insights(self):
        Request = self.env["equipment.operation.request"]
        Order = self.env["equipment.operation.order"]
        for dashboard in self:
            request_domain = dashboard._request_domain()
            dashboard.pending_request_count = Request.search_count(
                request_domain + [("state", "=", "submitted")]
            )
            dashboard.unallocated_request_count = Request.search_count(
                request_domain
                + [("state", "in", ["approved", "scheduled"]),
                   ("order_ids.assignment_ids", "not any", [("state", "=", "reserved")])]
            )
            order_domain = dashboard._order_domain()
            dashboard.active_order_count = Order.search_count(
                order_domain + [("state", "=", "running")]
            )
            dashboard.overdue_order_count = Order.search_count(
                order_domain
                + [
                    ("state", "in", ["scheduled", "running"]),
                    ("planned_end", "<", fields.Datetime.now()),
                ]
            )
            cohort = Request.search(dashboard._request_domain(cohort=True))
            dashboard.request_cohort_count = len(cohort)
            dashboard.completion_defined = bool(cohort)
            dashboard.request_completion = (
                100
                * len(cohort.filtered(lambda r: r.state in ("completed", "closed")))
                / len(cohort)
                if cohort
                else 0
            )
            responses = []
            for request in cohort:
                starts = request.order_ids.filtered(
                    lambda o: o.state != "cancelled" and o.actual_start
                ).mapped("actual_start")
                if starts and min(starts) >= request.request_date:
                    responses.append(
                        (min(starts) - request.request_date).total_seconds() / 3600
                    )
            dashboard.response_defined = bool(responses)
            dashboard.response_hours = (
                sum(responses) / len(responses) if responses else 0
            )
            completed = Order.search(
                dashboard._order_domain(cohort=True)
                + [("state", "=", "completed"), ("actual_end", "!=", False)]
            )
            dashboard.completed_order_count = len(completed)
            dashboard.adherence_defined = bool(completed)
            dashboard.schedule_adherence = (
                100
                * len(completed.filtered(lambda o: o.actual_end <= o.planned_end))
                / len(completed)
                if completed
                else 0
            )
            rows = []
            for category, unit, quantity, hours in self.env[
                "equipment.operation.log"
            ]._read_group(
                dashboard._log_period_domain() + [("state", "=", "approved")],
                ["category_id", "uom_id"],
                ["completed_quantity:sum", "productive_hours:sum"],
            ):
                # Benchmarks are current category standards, never historical targets.
                standard = (
                    category.standard_productivity
                    if category.operation_uom_id == unit
                    else 0
                )
                rows.append(
                    {
                        "key": f"{category.id}-{unit.id}",
                        "category": category.display_name,
                        "unit": unit.display_name,
                        "quantity": quantity or 0,
                        "hours": hours or 0,
                        "productivity": quantity / hours if hours else None,
                        "current_standard": standard or None,
                        "standard_attainment": quantity / (hours * standard) * 100
                        if hours and standard
                        else None,
                        "category_id": category.id,
                        "unit_id": unit.id,
                    }
                )
            dashboard.productivity_rows = rows

    def action_open_queue(self, queue):
        self.ensure_one()
        self.check_access("read")
        queues = {
            "pending": (
                "equipment.operation.request",
                self._request_domain() + [("state", "=", "submitted")],
            ),
            "unallocated": (
                "equipment.operation.request",
                self._request_domain()
                + [
                    ("state", "in", ["approved", "scheduled"]),
                    ("order_ids.assignment_ids", "not any", [("state", "=", "reserved")]),
                ],
            ),
            "active": (
                "equipment.operation.order",
                self._order_domain() + [("state", "=", "running")],
            ),
            "overdue": (
                "equipment.operation.order",
                self._order_domain()
                + [
                    ("state", "in", ["scheduled", "running"]),
                    ("planned_end", "<", fields.Datetime.now()),
                ],
            ),
        }
        if queue not in queues:
            raise ValidationError(_("Unknown dispatch queue."))
        model, domain = queues[queue]
        self.env[model].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Dispatch Queue"),
            "res_model": model,
            "view_mode": "list,form",
            "domain": domain,
        }

    def action_open_productivity(self, category_id, unit_id):
        self.ensure_one()
        action = self.action_open_logs()
        action["domain"] += [
            ("category_id", "=", int(category_id)),
            ("uom_id", "=", int(unit_id)),
        ]
        return action
