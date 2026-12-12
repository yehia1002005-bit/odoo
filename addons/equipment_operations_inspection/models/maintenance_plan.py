from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class MeterMaintenancePlan(models.Model):
    _name = "equipment.operation.maintenance.plan"
    _inherit = ["equipment.operation.mixin", "mail.thread", "mail.activity.mixin"]
    _description = "Meter Triggered Native Maintenance Plan"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    location_id = fields.Many2one(
        related="equipment_id.operation_location_id", store=True
    )
    meter_id = fields.Many2one(
        "equipment.operation.meter",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    interval = fields.Float(required=True, default=250, tracking=True)
    next_due_value = fields.Float(readonly=True, copy=False, tracking=True)
    block_when_due = fields.Boolean(default=True, tracking=True)
    duration = fields.Float(default=2, required=True)
    last_request_id = fields.Many2one(
        "maintenance.request",
        check_company=True,
        readonly=True,
        copy=False,
        ondelete="restrict",
    )
    replaces_plan_id = fields.Many2one(
        "equipment.operation.maintenance.plan",
        check_company=True,
        readonly=True,
        copy=False,
        ondelete="restrict",
    )
    replacement_document_id = fields.Many2one(
        "equipment.operation.meter.replacement",
        check_company=True,
        readonly=True,
        copy=False,
        ondelete="restrict",
    )
    completed_request_id = fields.Many2one(
        "maintenance.request", readonly=True, copy=False, ondelete="restrict"
    )
    lock_revision = fields.Integer(default=0, readonly=True, copy=False)
    _interval = models.Constraint(
        "CHECK(interval > 0 AND duration > 0 AND next_due_value >= 0)",
        "Maintenance interval and duration must be positive.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if set(vals) & {
                "replaces_plan_id",
                "replacement_document_id",
                "next_due_value",
                "last_request_id",
                "completed_request_id",
            }:
                raise AccessError(
                    _("Maintenance trigger evidence is action-controlled.")
                )
            meter = self.env["equipment.operation.meter"].browse(vals["meter_id"])
            meter.check_access("read")
            vals["next_due_value"] = meter.current_value + vals["interval"]
        return values

    @api.constrains("equipment_id", "meter_id")
    def _check_meter(self):
        for plan in self:
            if plan.meter_id.equipment_id != plan.equipment_id:
                raise ValidationError(
                    _("The maintenance meter must belong to the equipment.")
                )

    def write(self, vals):
        if set(vals) & {
            "replaces_plan_id",
            "replacement_document_id",
            "next_due_value",
            "last_request_id",
            "completed_request_id",
            "equipment_id",
            "meter_id",
            "company_id",
            "interval",
        }:
            raise AccessError(
                _(
                    "Create a new plan to change its meter, equipment or interval; retain service evidence."
                )
            )
        return super().write(vals)

    def _service_completed(self):
        self.equipment_id._lock()
        self._lock()
        for plan in self:
            if (
                plan.last_request_id.stage_id.done
                and plan.completed_request_id != plan.last_request_id
            ):
                super(MeterMaintenancePlan, plan.sudo()).write(
                    {
                        "next_due_value": plan.meter_id.current_value + plan.interval,
                        "completed_request_id": plan.last_request_id.id,
                    }
                )

    def action_check_due(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_inspection.group_maintenance"
        ):
            raise AccessError(
                _("Only equipment maintenance officers can run service plans.")
            )
        self.equipment_id._lock()
        self._lock()
        self._service_completed()
        for plan in self:
            if (
                not plan.active
                or not plan.meter_id.active
                or not plan.equipment_id.active
            ):
                continue
            if (
                plan.last_request_id
                and not plan.last_request_id.stage_id.done
                and not plan.last_request_id.archive
            ):
                continue
            if plan.meter_id.current_value < plan.next_due_value:
                continue
            now = fields.Datetime.now()
            request = self.env["maintenance.request"].create(
                {
                    "name": plan.name,
                    "equipment_id": plan.equipment_id.id,
                    "company_id": plan.company_id.id,
                    "maintenance_type": "preventive",
                    "schedule_date": now,
                    "schedule_end": now + timedelta(hours=plan.duration),
                    "description": _(
                        "Meter-triggered maintenance at %(value)s; due threshold %(threshold)s.",
                        value=plan.meter_id.current_value,
                        threshold=plan.next_due_value,
                    ),
                }
            )
            super(MeterMaintenancePlan, plan).write({"last_request_id": request.id})
            plan.message_post(
                body=_("Created native maintenance request: %s", request.display_name)
            )
        return True

    @api.model
    def _cron_check_due(self):
        for plan in self.search([("active", "=", True)]):
            with self.env.cr.savepoint():
                plan.action_check_due()


class NativeMaintenanceRequest(models.Model):
    _inherit = "maintenance.request"

    def write(self, vals):
        if (
            set(vals) & {"stage_id", "archive"}
            and self.filtered(lambda request: request.equipment_id.operation_enabled)
            and not self.env.su
            and not self.env.user.has_group(
                "equipment_operations_inspection.group_maintenance"
            )
        ):
            raise AccessError(
                _(
                    "Only equipment maintenance officers may change managed maintenance stages or archive them."
                )
            )
        result = super().write(vals)
        if "stage_id" in vals:
            # Advance only server-controlled evidence of completed linked native jobs.
            plans = (
                self.env["equipment.operation.maintenance.plan"]
                .sudo()
                .search(
                    [
                        (
                            "last_request_id",
                            "in",
                            self.filtered(lambda request: request.stage_id.done).ids,
                        )
                    ]
                )
            )
            plans._service_completed()
        return result


class Assignment(models.Model):
    _inherit = "equipment.operation.assignment"

    def _validate_reservation(self):
        result = super()._validate_reservation()
        plans = (
            self.env["equipment.operation.maintenance.plan"]
            .sudo()
            .search(
                [
                    ("equipment_id", "in", self.equipment_id.ids),
                    ("active", "=", True),
                    ("block_when_due", "=", True),
                ]
            )
        )
        if any(plan.meter_id.current_value >= plan.next_due_value for plan in plans):
            raise ValidationError(
                _("Due meter-based maintenance prevents equipment dispatch.")
            )
        return result


class Downtime(models.Model):
    _name = "equipment.operation.downtime"
    _inherit = "equipment.operation.document"
    _description = "Equipment Failure and Recovery Evidence"

    equipment_id = fields.Many2one(
        "maintenance.equipment",
        required=True,
        check_company=True,
        ondelete="restrict",
        index=True,
    )
    operation_log_id = fields.Many2one(
        "equipment.operation.log", check_company=True, ondelete="restrict"
    )
    reason = fields.Selection(
        [
            ("technical", "Technical Failure"),
            ("planned", "Planned Maintenance"),
            ("fuel", "Fuel Shortage"),
            ("operator", "Operator Unavailable"),
            ("goods", "Waiting for Goods"),
            ("customer", "Waiting for Customer"),
            ("site", "Site Conditions"),
            ("safety", "Safety Conditions"),
            ("other", "Other"),
        ],
        required=True,
        default="technical",
    )
    corrective_action = fields.Text()
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Stopped"),
            ("restored", "Restored / Awaiting Review"),
            ("approved", "Approved Recovery"),
        ],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    start = fields.Datetime(readonly=True, copy=False, index=True)
    date = fields.Date(readonly=True, copy=False, index=True)
    repair_date = fields.Date(readonly=True, copy=False, index=True)
    end = fields.Datetime(readonly=True, copy=False)
    repair_start = fields.Datetime(readonly=True, copy=False)
    repair_end = fields.Datetime(readonly=True, copy=False)
    restored_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    maintenance_id = fields.Many2one(
        "maintenance.request",
        check_company=True,
        readonly=True,
        copy=False,
        ondelete="restrict",
    )
    repair_hours = fields.Float(
        compute="_compute_duration", store=True, aggregator=False
    )
    downtime_hours = fields.Float(
        compute="_compute_duration", store=True, aggregator=False
    )
    active_key = fields.Char(compute="_compute_duration", store=True)
    _active_unique = models.Constraint(
        "UNIQUE(active_key)", "The equipment already has an unresolved downtime case."
    )

    @api.depends("repair_start", "repair_end", "start", "end", "equipment_id", "state")
    def _compute_duration(self):
        for case in self:
            case.downtime_hours = (
                (case.end - case.start).total_seconds() / 3600
                if case.end and case.start
                else 0
            )
            case.repair_hours = (
                (case.repair_end - case.repair_start).total_seconds() / 3600
                if case.repair_end and case.repair_start
                else 0
            )
            case.active_key = (
                str(case.equipment_id.id)
                if case.state in ("active", "restored")
                else False
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if set(vals) & {
                "date",
                "repair_date",
                "start",
                "end",
                "repair_start",
                "repair_end",
                "maintenance_id",
                "restored_by_id",
                "approved_by_id",
                "active_key",
                "repair_hours",
                "downtime_hours",
            }:
                raise AccessError(
                    _("Downtime evidence is populated only through operating controls.")
                )
        return values

    @api.constrains("equipment_id", "location_id", "operation_log_id")
    def _check_equipment(self):
        for case in self:
            if case.location_id != case.equipment_id.operation_location_id or (
                case.operation_log_id
                and case.operation_log_id.equipment_id != case.equipment_id
            ):
                raise ValidationError(
                    _("Downtime equipment, site and operating log must agree.")
                )

    def write(self, vals):
        if set(vals) & {
            "date",
            "repair_date",
            "start",
            "end",
            "repair_start",
            "repair_end",
            "maintenance_id",
            "restored_by_id",
            "approved_by_id",
            "active_key",
            "repair_hours",
            "downtime_hours",
        }:
            raise AccessError(
                _("Downtime evidence is populated only through operating controls.")
            )
        if set(vals) == {"corrective_action"} and all(
            case.state == "active" for case in self
        ):
            self.check_access("write")
            if not self.env.su and not (
                self.env.user.has_group(
                    "equipment_operations_management.group_supervisor"
                )
                or self.env.user.has_group(
                    "equipment_operations_inspection.group_maintenance"
                )
            ):
                raise AccessError(
                    _("Corrective action requires a supervisor or maintenance officer.")
                )
            return self._workflow_write(vals)
        return super().write(vals)

    def action_start(self):
        self._require_group("group_operator")
        self._lock()
        self.equipment_id._lock()
        for case in self:
            if case.state != "draft":
                raise UserError(_("Only draft downtime cases can start."))
            if self.sudo().search_count(
                [
                    ("equipment_id", "=", case.equipment_id.id),
                    ("state", "in", ["active", "restored"]),
                ],
                limit=1,
            ):
                raise UserError(
                    _("Resolve the equipment's existing downtime case first.")
                )
            if (
                not self.env.su
                and not self.env.user.has_group(
                    "equipment_operations_management.group_supervisor"
                )
                and (
                    not case.operation_log_id
                    or case.operation_log_id.operator_id != self.env.user
                )
            ):
                raise AccessError(
                    _(
                        "Operators may report downtime only for their assigned equipment log."
                    )
                )
            now = fields.Datetime.now()
            vals = {
                "state": "active",
                "start": now,
                "date": fields.Datetime.context_timestamp(
                    case.with_context(tz=case.location_id.timezone), now
                ).date(),
            }
            if case.reason == "technical":
                # HR Maintenance may replace native ownership with an employee rule.
                # Elevate only this validated fault's fixed native document values.
                request = (
                    self.env["maintenance.request"]
                    .sudo()
                    .with_company(case.company_id)
                    .create(
                        {
                            "name": case.name,
                            "equipment_id": case.equipment_id.id,
                            "company_id": case.company_id.id,
                            "maintenance_type": "corrective",
                        }
                    )
                )
                request.message_subscribe(partner_ids=case.create_uid.partner_id.ids)
                vals["maintenance_id"] = request.id
            case._workflow_write(vals)
            case.equipment_id.sudo()._set_operation_state(
                "broken" if case.reason == "technical" else "paused", source=case
            )
        return True

    def action_start_repair(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_inspection.group_maintenance"
        ):
            raise AccessError(_("Only maintenance officers can record repair work."))
        self._lock()
        if any(
            case.state != "active" or case.reason != "technical" or case.repair_start
            for case in self
        ):
            raise UserError(_("Start repair once for an active technical failure."))
        return self._workflow_write({"repair_start": fields.Datetime.now()})

    def action_restore(self):
        self._require_group("group_supervisor")
        self._lock()
        for case in self:
            if case.state != "active" or not case.corrective_action:
                raise UserError(
                    _("Record corrective action before restoring an active case.")
                )
            if case.reason == "technical" and (
                not case.repair_start or not case.maintenance_id.stage_id.done
            ):
                raise UserError(
                    _(
                        "Record repair start and complete native maintenance before restoration."
                    )
                )
            now = fields.Datetime.now()
            if now < case.start or (case.repair_start and now < case.repair_start):
                raise ValidationError(
                    _("Restoration cannot precede the stop or repair start.")
                )
            case._workflow_write(
                {
                    "state": "restored",
                    "end": now,
                    "repair_end": now if case.repair_start else False,
                    "repair_date": fields.Datetime.context_timestamp(
                        case.with_context(tz=case.location_id.timezone), now
                    ).date()
                    if case.repair_start
                    else False,
                    "restored_by_id": self.env.uid,
                }
            )
        return True

    def action_approve(self):
        self._require_group("group_supervisor")
        self._lock()
        self.equipment_id._lock()
        for case in self:
            if case.state != "restored" or self.env.user in (
                case.create_uid | case.restored_by_id
            ):
                raise UserError(
                    _("Recovery requires an independent supervisor after restoration.")
                )
            case._workflow_write({"state": "approved", "approved_by_id": self.env.uid})
            if case.equipment_id.operation_state in ("broken", "paused", "maintenance"):
                case.equipment_id.sudo()._set_operation_state("available", source=case)
        return True


class Equipment(models.Model):
    _inherit = "maintenance.equipment"

    def _has_critical_defect(self):
        return super()._has_critical_defect() or bool(
            self.env["equipment.operation.downtime"]
            .sudo()
            .search_count(
                [
                    ("equipment_id", "in", self.ids),
                    ("state", "in", ["active", "restored"]),
                ],
                limit=1,
            )
        )


class MeterReplacementMaintenance(models.Model):
    _inherit = "equipment.operation.meter"

    def _after_replacement(self, new_meter, document):
        result = super()._after_replacement(new_meter, document)
        self.ensure_one()
        plans = (
            self.env["equipment.operation.maintenance.plan"]
            .sudo()
            .search([("meter_id", "=", self.id), ("active", "=", True)])
        )
        plans._lock()
        for plan in plans:
            remaining = max(0, plan.next_due_value - document.closing_value)
            replacement = (
                self.env["equipment.operation.maintenance.plan"]
                .sudo()
                .create(
                    {
                        "name": plan.name + " / " + new_meter.name,
                        "company_id": plan.company_id.id,
                        "equipment_id": plan.equipment_id.id,
                        "meter_id": new_meter.id,
                        "interval": plan.interval,
                        "block_when_due": plan.block_when_due,
                        "duration": plan.duration,
                    }
                )
            )
            values = {
                "next_due_value": document.initial_value + remaining,
                "replaces_plan_id": plan.id,
                "replacement_document_id": document.id,
            }
            if (
                plan.last_request_id
                and not plan.last_request_id.stage_id.done
                and not plan.last_request_id.archive
            ):
                values["last_request_id"] = plan.last_request_id.id
            super(MeterMaintenancePlan, replacement).write(values)
            plan.write({"active": False})
            replacement.message_post(
                body=_(
                    "Meter replacement %s preserved the remaining service interval.",
                    document.name,
                )
            )
        return result
