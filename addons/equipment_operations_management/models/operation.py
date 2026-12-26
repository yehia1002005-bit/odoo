from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from ..numbering import ensure_shared_sequences


class OperationDocument(models.AbstractModel):
    _name = "equipment.operation.document"
    _inherit = ["equipment.operation.mixin", "mail.thread", "mail.activity.mixin"]
    _description = "Controlled Equipment Workflow Document"
    _order = "id desc"

    name = fields.Char(
        string="Document Number", required=True, default=lambda self: _("New"), copy=False, readonly=True, index=True
    )
    location_id = fields.Many2one(
        "equipment.operation.location",
        required=True,
        check_company=True,
        ondelete="restrict",
        tracking=True,
    )
    lock_revision = fields.Integer(default=0, readonly=True, copy=False)
    note = fields.Text()
    _document_number_unique = models.Constraint(
        "UNIQUE(company_id, name)", "Document numbers must be unique within the company.")

    @api.model
    def _ensure_numbering_fallbacks(self, template_xmlids):
        """Install shared fallbacks without modifying scoped counters or policies."""
        ensure_shared_sequences(self.env, self.env['ir.sequence'].browse([
            self.env.ref(xmlid).id for xmlid in template_xmlids]))
        return True

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if vals.get("state", "draft") != "draft":
                raise AccessError(_("New documents must start in draft."))
            number = (self.env["ir.sequence"].with_company(vals["company_id"])
                      .next_by_code(self._name))
            if not number:
                raise ValidationError(_("Document numbering is not configured. Ask an administrator to configure the sequence before creating this document."))
            vals["name"] = number
        return values

    def write(self, vals):
        if set(vals) & {"state", "name", "company_id"}:
            raise AccessError(
                _("Workflow state and document identity cannot be changed directly.")
            )
        if set(vals) - {"message_follower_ids", "activity_ids"} and any(
            r.state != "draft" for r in self
        ):
            raise UserError(_("Return the document to draft before editing it."))
        return super().write(vals)

    def _workflow_write(self, vals):
        return super().write(vals)

    def _transition(self, target, sources, group):
        self._require_group(group)
        self._lock()
        if any(record.state not in sources for record in self):
            raise UserError(
                _("This workflow transition is not allowed from the current state.")
            )
        return self._workflow_write({"state": target})

    @api.ondelete(at_uninstall=False)
    def _unlink_except_draft(self):
        if any(record.state != "draft" for record in self):
            raise UserError(_("Only draft documents can be deleted."))


class OperationRequest(models.Model):
    _name = "equipment.operation.request"
    _inherit = ["equipment.operation.document"]
    _description = "Equipment Operation Request"

    name = fields.Char(string="Request Number")

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("scheduled", "Scheduled"),
            ("assigned", "Assigned"),
            ("running", "In Progress"),
            ("completed", "Completed"),
            ("closed", "Closed"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        default="draft",
        copy=False,
        tracking=True,
        index=True,
    )
    request_date = fields.Datetime(
        required=True, default=fields.Datetime.now, readonly=True
    )
    requester_id = fields.Many2one(
        "res.users",
        required=True,
        default=lambda self: self.env.user,
        check_company=True,
        readonly=True,
    )
    operation_type_id = fields.Many2one(
        "equipment.operation.type",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    category_id = fields.Many2one(
        "maintenance.equipment.category",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    requested_equipment_count = fields.Integer(required=True, default=1)
    purpose = fields.Text(required=True)
    planned_start = fields.Datetime(required=True, index=True)
    planned_end = fields.Datetime(required=True)
    target_quantity = fields.Float()
    uom_id = fields.Many2one("uom.uom", required=True)
    priority = fields.Selection(
        [("0", "Normal"), ("1", "High"), ("2", "Urgent")], default="0", required=True
    )
    customer_id = fields.Many2one("res.partner", check_company=True)
    approver_id = fields.Many2one("res.users", readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    decision_reason = fields.Text(copy=False, tracking=True)
    order_ids = fields.One2many("equipment.operation.order", "request_id", copy=False)
    _period = models.Constraint(
        "CHECK(planned_end > planned_start)", "End must be later than start."
    )
    _positive = models.Constraint(
        "CHECK(requested_equipment_count > 0 AND target_quantity >= 0)",
        "Requested equipment count must be positive and target quantity nonnegative.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if not self.env.su and vals["requester_id"] != self.env.uid:
                raise AccessError(_("Create requests in your own name."))
            if vals.get("approver_id") or vals.get("approved_at"):
                raise AccessError(
                    _("Approval evidence is populated only by approval actions.")
                )
        return values

    def write(self, vals):
        if set(vals) & {"requester_id", "approver_id", "approved_at", "request_date"}:
            raise AccessError(_("Request and approval identities are protected."))
        if set(vals) == {"decision_reason"} and all(
            r.state in {"submitted", "approved", "scheduled", "assigned"} for r in self
        ):
            self._require_group("group_supervisor")
            return self._workflow_write(vals)
        return super().write(vals)

    def action_submit(self):
        result = self._transition("submitted", {"draft"}, "group_requester")
        self.filtered("decision_reason")._workflow_write({"decision_reason": False})
        return result

    def action_approve(self):
        self._require_group("group_supervisor")
        self._lock()
        for request in self:
            if request.state != "submitted":
                raise UserError(_("Only submitted requests can be approved."))
            if request.requester_id == self.env.user:
                raise UserError(_("The requester cannot approve their own request."))
        return self._workflow_write(
            {
                "state": "approved",
                "approver_id": self.env.uid,
                "approved_at": fields.Datetime.now(),
            }
        )

    def _require_decision_reason(self):
        self._require_group("group_supervisor")
        self._lock()
        if any(not (request.decision_reason or "").strip() for request in self):
            raise ValidationError(_("Enter a reason before rejecting, cancelling or returning the request."))

    def action_reject(self):
        self._require_decision_reason()
        return self._transition("rejected", {"submitted"}, "group_supervisor")

    def action_return_to_draft(self):
        self._require_decision_reason()
        if any(request.order_ids for request in self):
            raise UserError(
                _("A request with work orders cannot be returned to draft.")
            )
        return self._transition(
            "draft", {"submitted", "rejected", "approved"}, "group_supervisor"
        )

    def action_close(self):
        return self._transition("closed", {"completed"}, "group_supervisor")

    def action_cancel(self):
        self._require_decision_reason()
        if any(order.state != "cancelled" for order in self.order_ids):
            raise UserError(_("Cancel work orders before cancelling their request."))
        return self._transition(
            "cancelled",
            {"draft", "submitted", "approved", "scheduled", "assigned"},
            "group_supervisor",
        )

    def _order_creation_values(self):
        self.ensure_one()
        return [{
            "request_id": self.id,
            "company_id": self.company_id.id,
            "location_id": self.location_id.id,
            "planned_start": self.planned_start,
            "planned_end": self.planned_end,
        }]

    def action_create_order(self):
        self.ensure_one()
        self._require_group("group_dispatcher")
        self._lock()
        if self.state not in ("approved", "scheduled", "assigned", "running"):
            raise UserError(_("An approved request is required."))
        orders = self.env["equipment.operation.order"]
        for values in self._order_creation_values():
            # Repeated intent reopens the current planning document. Scheduled /
            # completed orders remain distinct and additional shifts remain legal.
            draft = orders.search([
                ("request_id", "=", self.id),
                ("request_line_id", "=", values.get("request_line_id", False)),
                ("state", "=", "draft"),
                ("planned_start", "=", values["planned_start"]),
                ("planned_end", "=", values["planned_end"]),
            ], order="id", limit=1)
            orders |= draft or orders.create(values)
        action = {"type": "ir.actions.act_window", "res_model": orders._name,
                  "view_mode": "form" if len(orders) == 1 else "list,form"}
        if len(orders) == 1:
            action["res_id"] = orders.id
        else:
            action["domain"] = [("id", "in", orders.ids)]
        return action


class OperationOrder(models.Model):
    _name = "equipment.operation.order"
    _inherit = ["equipment.operation.document"]
    _description = "Equipment Work Order"

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("scheduled", "Scheduled"),
            ("running", "In Progress"),
            ("completed", "Completed"),
            ("closed", "Closed"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        default="draft",
        copy=False,
        tracking=True,
        index=True,
    )
    request_id = fields.Many2one(
        "equipment.operation.request",
        required=True,
        check_company=True,
        ondelete="restrict",
        index=True,
    )
    operation_type_id = fields.Many2one(
        related="request_id.operation_type_id", store=True
    )
    planned_start = fields.Datetime(required=True, index=True)
    planned_end = fields.Datetime(required=True)
    supervisor_id = fields.Many2one(
        "res.users", check_company=True, default=lambda self: self.env.user
    )
    actual_start = fields.Datetime(readonly=True, copy=False)
    actual_end = fields.Datetime(readonly=True, copy=False)
    assignment_ids = fields.One2many(
        "equipment.operation.assignment", "order_id", copy=False
    )
    _period = models.Constraint(
        "CHECK(planned_end > planned_start)", "End must be later than start."
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            request = self.env["equipment.operation.request"].browse(vals["request_id"])
            if request.state not in ("approved", "scheduled", "assigned", "running"):
                raise ValidationError(
                    _("New work orders require an active approved request.")
                )
        return values

    @api.constrains("request_id", "location_id", "company_id")
    def _check_request(self):
        for order in self:
            if order.request_id.state not in (
                "approved",
                "scheduled",
                "assigned",
                "running",
                "completed",
                "closed",
            ):
                raise ValidationError(_("The source request must be approved."))
            if order.location_id != order.request_id.location_id:
                raise ValidationError(_("Work order must use its request location."))

    def write(self, vals):
        if set(vals) & {"request_id", "actual_start", "actual_end"}:
            raise AccessError(
                _("Work order source and execution times are controlled.")
            )
        if set(vals) & {
            "planned_start",
            "planned_end",
            "location_id",
        } and self.assignment_ids.filtered(lambda a: a.state == "reserved"):
            raise UserError(
                _("Cancel existing assignments before rescheduling the order.")
            )
        return super().write(vals)

    def action_schedule(self):
        self._require_group("group_dispatcher")
        self.request_id._lock()
        self._lock()
        if any(
            not order.assignment_ids.filtered(lambda a: a.state == "reserved")
            for order in self
        ):
            raise UserError(
                _("Reserve at least one equipment and operator assignment.")
            )
        self.assignment_ids.filtered(
            lambda a: a.state == "reserved"
        )._validate_reservation()
        self._transition("scheduled", {"draft"}, "group_dispatcher")
        return True

    def action_start(self):
        self._require_group("group_supervisor")
        self.request_id._lock()
        self._lock()
        self.assignment_ids.filtered(
            lambda a: a.state == "reserved"
        )._validate_reservation()
        self._transition("running", {"scheduled"}, "group_supervisor")
        self._workflow_write({"actual_start": fields.Datetime.now()})
        self.request_id._workflow_write({"state": "running"})
        return True

    def action_cancel(self):
        self._require_group("group_dispatcher")
        self.request_id._lock()
        self._lock()
        self._transition("cancelled", {"draft", "scheduled"}, "group_dispatcher")
        self.assignment_ids._release("cancelled")
        return True


class OperatorQualification(models.Model):
    _name = "equipment.operation.operator.qualification"
    _inherit = ["equipment.operation.mixin", "mail.thread", "mail.activity.mixin"]
    _description = "Operator Category Qualification"
    _order = "valid_until, id"

    operator_id = fields.Many2one(
        "res.users", required=True, check_company=True, ondelete="restrict", index=True
    )
    category_id = fields.Many2one(
        "maintenance.equipment.category",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    certificate = fields.Char(required=True, tracking=True)
    valid_from = fields.Date(required=True, tracking=True)
    valid_until = fields.Date(required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    _period = models.Constraint(
        "CHECK(valid_until >= valid_from)",
        "Qualification expiry cannot precede its start date.",
    )


    @api.model
    def _cron_qualification_renewal(self):
        from datetime import timedelta
        deadline = fields.Date.today() + timedelta(days=30)
        qualifications = self.search([("active", "=", True), ("valid_until", "<=", deadline)])
        todo = self.env.ref("mail.mail_activity_data_todo")
        created = 0
        for qualification in qualifications:
            if not qualification.operator_id.active:
                continue
            pending = qualification.activity_ids.filtered(
                lambda activity: activity.activity_type_id == todo
                and activity.user_id == qualification.operator_id
                and activity.date_deadline == qualification.valid_until
            )
            if not pending:
                qualification.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=qualification.operator_id.id,
                    date_deadline=qualification.valid_until,
                    summary=_("Renew operator qualification"),
                )
                created += 1
        return created


class OperationAssignment(models.Model):
    _name = "equipment.operation.assignment"
    _inherit = ["equipment.operation.mixin", "mail.thread", "mail.activity.mixin"]
    _description = "Equipment and Operator Reservation"
    _order = "planned_start, id"
    _rec_name = "order_id"

    order_id = fields.Many2one(
        "equipment.operation.order",
        required=True,
        check_company=True,
        ondelete="restrict",
        index=True,
    )
    location_id = fields.Many2one(related="order_id.location_id", store=True)
    equipment_id = fields.Many2one(
        "maintenance.equipment",
        required=True,
        check_company=True,
        ondelete="restrict",
        index=True,
    )
    operator_id = fields.Many2one(
        "res.users", required=True, check_company=True, ondelete="restrict", index=True
    )
    planned_start = fields.Datetime(required=True, index=True)
    planned_end = fields.Datetime(required=True, index=True)
    state = fields.Selection(
        [
            ("reserved", "Reserved"),
            ("completed", "Completed"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        default="reserved",
        readonly=True,
        copy=False,
        tracking=True,
        index=True,
    )
    lock_revision = fields.Integer(default=0, readonly=True, copy=False)
    _period = models.Constraint(
        "CHECK(planned_end > planned_start)",
        "Reservation end must be later than start.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_management.group_dispatcher"
        ):
            raise AccessError(_("Only dispatchers can reserve resources."))
        for vals in values:
            if vals["state"] != "reserved":
                raise AccessError(_("A new assignment must be reserved."))
        return values

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if any(record.order_id.state != "draft" for record in records):
            raise UserError(_("Add reservations while the work order is in draft."))
        records._validate_reservation()
        return records

    def write(self, vals):
        if set(vals) - {"message_follower_ids", "activity_ids"}:
            raise UserError(
                _(
                    "Assignments are immutable. Cancel and create a new assignment to reschedule."
                )
            )
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_assignment(self):
        raise UserError(_("Cancel reservations instead of deleting their audit trail."))

    def action_cancel(self):
        self._require_group("group_dispatcher")
        self._lock()
        if any(r.order_id.state != "draft" for r in self):
            raise UserError(
                _("Cancel the work order to release a scheduled assignment.")
            )
        return self._release("cancelled")

    def _release(self, state):
        self.equipment_id._lock()
        return super().write({"state": state})

    def _validate_reservation(self):
        self.check_access("read")
        self.equipment_id._lock()
        # Lock only the technical resource revision; no user permissions/identity
        # are changed. This serializes cross-equipment reservations of one operator.
        operators = self.operator_id.sorted("id")
        self.env.cr.execute(
            "SELECT id FROM res_users WHERE id IN %s ORDER BY id FOR NO KEY UPDATE",
            (tuple(operators.ids) or (0,),),
        )
        self.env.cr.execute(
            "UPDATE res_users SET equipment_lock_revision = equipment_lock_revision + 1 WHERE id IN %s",
            (tuple(operators.ids) or (0,),),
        )
        for assignment in self:
            equipment = assignment.equipment_id
            order = assignment.order_id
            if (
                assignment.company_id != order.company_id
                or equipment.company_id != order.company_id
            ):
                raise ValidationError(
                    _(
                        "Assignment, equipment and order must belong to the same company."
                    )
                )
            if (
                not equipment.operation_enabled
                or not equipment.active
                or equipment.operation_location_id != assignment.location_id
            ):
                raise ValidationError(
                    _(
                        "Equipment must be managed, active and present at the operating site."
                    )
                )
            if equipment.operation_state in (
                "broken",
                "maintenance",
                "inspection",
                "out_of_service",
                "disposed",
            ):
                raise ValidationError(_("This equipment is not ready for operation."))
            if equipment.category_id != order.operation_category_id:
                raise ValidationError(
                    _("Equipment category does not match the request.")
                )
            if (
                order.operation_type_id.category_ids
                and equipment.category_id not in order.operation_type_id.category_ids
            ):
                raise ValidationError(
                    _("Equipment category is not permitted for this operation.")
                )
            if (
                not assignment.operator_id.active
                or assignment.operator_id.share
                or assignment.company_id not in assignment.operator_id.company_ids
            ):
                raise ValidationError(
                    _(
                        "The operator must be an active internal user in the operating company."
                    )
                )
            if (
                assignment.planned_start < order.planned_start
                or assignment.planned_end > order.planned_end
            ):
                raise ValidationError(
                    _("Assignment must fit within the work order planned period.")
                )
            # Safety checks cannot depend on record rules hiding another department's
            # reservation or maintenance. Only existence is queried for validated resources.
            conflict = self.sudo().search_count(
                [
                    ("id", "!=", assignment.id),
                    ("state", "=", "reserved"),
                    ("planned_start", "<", assignment.planned_end),
                    ("planned_end", ">", assignment.planned_start),
                    "|",
                    ("equipment_id", "=", equipment.id),
                    ("operator_id", "=", assignment.operator_id.id),
                ],
                limit=1,
            )
            if conflict:
                raise ValidationError(
                    _("Equipment or operator is already reserved during this period.")
                )
            maintenance = (
                self.env["maintenance.request"]
                .sudo()
                .search_count(
                    [
                        ("equipment_id", "=", equipment.id),
                        ("archive", "=", False),
                        ("stage_id.done", "=", False),
                        "|",
                        ("maintenance_type", "=", "corrective"),
                        "&",
                        ("schedule_date", "<", assignment.planned_end),
                        ("schedule_end", ">", assignment.planned_start),
                    ],
                    limit=1,
                )
            )
            if maintenance:
                raise ValidationError(
                    _(
                        "Open corrective or overlapping planned maintenance prevents operation."
                    )
                )
            if order.operation_type_id.qualification_required:
                local = assignment.with_context(tz=assignment.location_id.timezone)
                first_date = fields.Datetime.context_timestamp(
                    local, assignment.planned_start
                ).date()
                last_date = fields.Datetime.context_timestamp(
                    local, assignment.planned_end
                ).date()
                qualified = self.env[
                    "equipment.operation.operator.qualification"
                ].search_count(
                    [
                        ("operator_id", "=", assignment.operator_id.id),
                        ("company_id", "=", assignment.company_id.id),
                        ("category_id", "=", equipment.category_id.id),
                        ("active", "=", True),
                        ("valid_from", "<=", first_date),
                        ("valid_until", ">=", last_date),
                    ],
                    limit=1,
                )
                if not qualified:
                    raise ValidationError(
                        _(
                            "The operator needs a valid category qualification covering the entire assignment."
                        )
                    )
        return True
