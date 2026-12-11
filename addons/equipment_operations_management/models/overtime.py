from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class ExecutionException(models.Model):
    _name = "equipment.operation.execution.exception"
    _inherit = "equipment.operation.document"
    _description = "Equipment Overtime Authorization"

    log_id = fields.Many2one(
        "equipment.operation.log",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    equipment_id = fields.Many2one(related="log_id.equipment_id", store=True)
    operator_id = fields.Many2one(related="log_id.operator_id", store=True)
    reason = fields.Text(required=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        copy=False,
        required=True,
        readonly=True,
        tracking=True,
    )
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    _log_unique = models.Constraint(
        "UNIQUE(log_id)", "This log already has an overtime authorization."
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        for vals in vals_list:
            if set(vals) & {"approved_by_id", "approved_at"}:
                raise AccessError(_("Overtime approval evidence is protected."))
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            log = self.env["equipment.operation.log"].browse(vals["log_id"])
            log.check_access("read")
            if log.state != "finished" or not log.overtime_hours:
                raise ValidationError(
                    _(
                        "An overtime exception requires a finished log beyond its authorized end."
                    )
                )
            if (
                not self.env.su
                and log.operator_id != self.env.user
                and not self.env.user.has_group(
                    "equipment_operations_management.group_supervisor"
                )
            ):
                raise AccessError(
                    _("Report overtime only for your assigned operating log.")
                )
            vals.update(company_id=log.company_id.id, location_id=log.location_id.id)
        return values

    def write(self, vals):
        if set(vals) & {"approved_by_id", "approved_at", "log_id"}:
            raise AccessError(_("Overtime source and approval evidence are protected."))
        return super().write(vals)

    def action_submit(self):
        return self._transition("submitted", {"draft"}, "group_requester")

    def action_approve(self):
        self._require_group("group_supervisor")
        self._lock()
        self.log_id._lock()
        if any(
            record.state != "submitted"
            or record.create_uid == self.env.user
            or record.operator_id == self.env.user
            for record in self
        ):
            raise UserError(
                _("An independent supervisor must approve submitted overtime.")
            )
        return self._workflow_write(
            {
                "state": "approved",
                "approved_by_id": self.env.uid,
                "approved_at": fields.Datetime.now(),
            }
        )

    def action_reject(self):
        return self._transition("rejected", {"submitted"}, "group_supervisor")

    def action_return(self):
        if not self.env.su and any(
            record.create_uid != self.env.user for record in self
        ):
            raise AccessError(
                _("Only the exception requester may revise a rejected request.")
            )
        return self._transition("draft", {"rejected"}, "group_requester")


class OperationLog(models.Model):
    _inherit = "equipment.operation.log"

    overtime_hours = fields.Float(
        compute="_compute_overtime", store=True, aggregator=False
    )
    exception_ids = fields.One2many(
        "equipment.operation.execution.exception", "log_id", readonly=True, copy=False
    )

    @api.depends("actual_end", "assignment_id.planned_end")
    def _compute_overtime(self):
        for log in self:
            log.overtime_hours = (
                max(
                    0,
                    (log.actual_end - log.assignment_id.planned_end).total_seconds()
                    / 3600,
                )
                if log.actual_end
                else 0
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(set(vals) & {"overtime_hours", "exception_ids"} for vals in values):
            raise AccessError(
                _("Overtime duration and authorization links are server-controlled.")
            )
        return values

    def write(self, vals):
        if set(vals) & {"overtime_hours", "exception_ids"}:
            raise AccessError(
                _("Overtime duration and authorization links are server-controlled.")
            )
        return super().write(vals)

    def _check_overtime_authorized(self):
        for log in self:
            if log.overtime_hours and not log.exception_ids.filtered(
                lambda record: record.state == "approved"
            ):
                raise UserError(
                    _(
                        "Obtain independent overtime authorization before submitting or approving this log."
                    )
                )

    def action_submit(self):
        self._check_overtime_authorized()
        return super().action_submit()

    def action_approve(self):
        self._check_overtime_authorized()
        return super().action_approve()

    def action_request_overtime(self):
        self.ensure_one()
        self._check_operator()
        return {
            "type": "ir.actions.act_window",
            "name": _("Overtime Authorization"),
            "res_model": "equipment.operation.execution.exception",
            "view_mode": "form",
            "res_id": self.exception_ids.id or False,
            "context": {
                "default_log_id": self.id,
                "default_company_id": self.company_id.id,
                "default_location_id": self.location_id.id,
            },
        }
