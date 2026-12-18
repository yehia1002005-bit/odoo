from odoo import api, fields, models, _
from odoo.fields import Domain
from odoo.exceptions import AccessError, UserError, ValidationError


class RequestLine(models.Model):
    _name = "equipment.operation.request.line"
    _description = "Equipment Request Category and Output"
    _check_company_auto = True
    _order = "sequence, id"

    request_id = fields.Many2one(
        "equipment.operation.request", required=True, ondelete="cascade", index=True
    )
    company_id = fields.Many2one(related="request_id.company_id", store=True)
    location_id = fields.Many2one(related="request_id.location_id", store=True)
    sequence = fields.Integer(default=10)
    category_id = fields.Many2one(
        "maintenance.equipment.category", required=True, check_company=True
    )
    equipment_count = fields.Integer(default=1, required=True)
    target_quantity = fields.Float(aggregator=False)
    uom_id = fields.Many2one("uom.uom", required=True)
    _positive = models.Constraint(
        "CHECK(equipment_count > 0 AND target_quantity >= 0)",
        "Equipment count must be positive and target output nonnegative.",
    )

    def _check_parent_edit(self):
        self.request_id.check_access("write")
        if any(r.state != "draft" for r in self.request_id):
            raise UserError(
                _("Request lines can change only while the request is in draft.")
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            parent = self.env["equipment.operation.request"].browse(
                vals.get("request_id")
            )
            parent.check_access("write")
            if parent.state != "draft":
                raise UserError(
                    _("Request lines can change only while the request is in draft.")
                )
        return super().create(vals_list)

    def write(self, vals):
        self._check_parent_edit()
        if "request_id" in vals:
            raise AccessError(_("A request line cannot be moved to another request."))
        return super().write(vals)

    def unlink(self):
        self._check_parent_edit()
        return super().unlink()


class ApprovalRule(models.Model):
    _name = "equipment.operation.approval.rule"
    _inherit = "equipment.operation.mixin"
    _description = "Equipment Request Approval Tier"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    location_id = fields.Many2one("equipment.operation.location", check_company=True)
    operation_type_id = fields.Many2one("equipment.operation.type", check_company=True)
    minimum_hours = fields.Float(default=0)
    minimum_equipment_count = fields.Integer(default=0)
    group_id = fields.Many2one("res.groups", required=True, ondelete="restrict")
    _threshold = models.Constraint(
        "CHECK(minimum_hours >= 0 AND minimum_equipment_count >= 0)",
        "Approval thresholds cannot be negative.",
    )


class RequestApproval(models.Model):
    _name = "equipment.operation.request.approval"
    _description = "Immutable Equipment Approval Evidence"
    _order = "sequence, id"

    request_id = fields.Many2one(
        "equipment.operation.request", required=True, ondelete="restrict", index=True
    )
    company_id = fields.Many2one(related="request_id.company_id", store=True)
    location_id = fields.Many2one(related="request_id.location_id", store=True)
    sequence = fields.Integer(required=True)
    name = fields.Char(required=True)
    group_id = fields.Many2one("res.groups", required=True, ondelete="restrict")
    cycle = fields.Integer(required=True)
    state = fields.Selection(
        [("pending", "Pending"), ("approved", "Approved"), ("void", "Superseded")],
        default="pending",
        required=True,
    )
    approver_id = fields.Many2one("res.users", readonly=True)
    approved_at = fields.Datetime(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_("Approval evidence is created only by submission."))

    def write(self, vals):
        raise AccessError(_("Approval evidence is action-controlled."))

    @api.ondelete(at_uninstall=False)
    def _retain(self):
        raise UserError(_("Approval evidence cannot be deleted."))

    @api.model
    def _snapshot(self, vals):
        return super(RequestApproval, self.sudo()).create(vals)

    def _record_decision(self, vals):
        return super(RequestApproval, self.sudo()).write(vals)


class OperationRequest(models.Model):
    _inherit = "equipment.operation.request"

    line_ids = fields.One2many(
        "equipment.operation.request.line", "request_id", copy=True
    )
    approval_ids = fields.One2many(
        "equipment.operation.request.approval", "request_id", readonly=True, copy=False
    )
    approval_cycle = fields.Integer(default=0, readonly=True, copy=False)
    pending_approval_group_id = fields.Many2one(
        "res.groups", compute="_compute_approval_routing", store=True, index=True,
        string="Next Approval Role")
    current_reviewer_ids = fields.Many2many(
        "res.users", compute="_compute_approval_routing", store=True, context={"active_test": False},
        string="Current Cycle Reviewers")
    can_approve = fields.Boolean(compute="_compute_can_approve", search="_search_can_approve")

    @api.depends("approval_ids.state", "approval_ids.cycle", "approval_ids.group_id",
                 "approval_ids.approver_id", "approval_ids.sequence", "approval_cycle", "state")
    def _compute_approval_routing(self):
        for request in self:
            steps = request.approval_ids.filtered(lambda step: step.cycle == request.approval_cycle)
            pending = steps.filtered(lambda step: step.state == "pending").sorted("sequence")[:1]
            request.pending_approval_group_id = pending.group_id if request.state == "submitted" else False
            request.current_reviewer_ids = steps.filtered(lambda step: step.state == "approved").approver_id

    @api.model
    def _search_can_approve(self, operator, value):
        if operator not in ("in", "not in"):
            return NotImplemented
        user = self.env.user
        role = Domain("pending_approval_group_id", "in", user.all_group_ids.ids)
        if user.has_group("equipment_operations_management.group_supervisor"):
            role |= Domain("pending_approval_group_id", "=", False)
        eligible = (Domain("state", "=", "submitted") &
                    Domain("requester_id", "!=", user.id) &
                    Domain("current_reviewer_ids", "not in", [user.id]) & role)
        matches_true = True in value
        matches_false = False in value
        if matches_true and matches_false:
            return Domain.TRUE if operator == "in" else Domain.FALSE
        if not matches_true and not matches_false:
            return Domain.FALSE if operator == "in" else Domain.TRUE
        return eligible if matches_true == (operator == "in") else ~eligible

    @api.depends_context("uid")
    @api.depends("state", "approval_ids.state", "approval_ids.approver_id", "approval_cycle", "requester_id")
    def _compute_can_approve(self):
        for request in self:
            steps = request.approval_ids.filtered(
                lambda step: (
                    step.cycle == request.approval_cycle and step.state == "pending"
                )
            )[:1]
            request.can_approve = (
                request.state == "submitted"
                and request.requester_id != self.env.user
                and self.env.user not in request.approval_ids.filtered(
                    lambda step: step.cycle == request.approval_cycle and step.state == "approved").approver_id
                and (
                    steps.group_id in self.env.user.all_group_ids
                    if steps
                    else self.env.user.has_group(
                        "equipment_operations_management.group_supervisor"
                    )
                )
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(
            any(vals.get(name) for name in ("approval_ids", "approval_cycle", "pending_approval_group_id", "current_reviewer_ids")) for vals in values
        ):
            raise AccessError(_("Approval evidence is action-controlled."))
        return values

    def write(self, vals):
        if set(vals) & {"approval_ids", "approval_cycle", "pending_approval_group_id", "current_reviewer_ids"}:
            raise AccessError(_("Approval evidence is action-controlled."))
        return super().write(vals)

    def action_submit(self):
        result = super().action_submit()
        for request in self:
            hours = (request.planned_end - request.planned_start).total_seconds() / 3600
            count = (
                sum(request.line_ids.mapped("equipment_count"))
                if request.line_ids
                else request.requested_equipment_count
            )
            rules = (
                self.env["equipment.operation.approval.rule"]
                .sudo()
                .search(
                    [
                        ("company_id", "=", request.company_id.id),
                        ("minimum_hours", "<=", hours),
                        ("minimum_equipment_count", "<=", count),
                        "|",
                        ("location_id", "=", False),
                        ("location_id", "=", request.location_id.id),
                        "|",
                        ("operation_type_id", "=", False),
                        ("operation_type_id", "=", request.operation_type_id.id),
                    ]
                )
            )
            cycle = request.approval_cycle + 1
            request._workflow_write({"approval_cycle": cycle})
            if rules:
                self.env["equipment.operation.request.approval"]._snapshot(
                    [
                        {
                            "request_id": request.id,
                            "sequence": index,
                            "name": rule.name,
                            "group_id": rule.group_id.id,
                            "cycle": cycle,
                        }
                        for index, rule in enumerate(rules, 1)
                    ]
                )
        return result

    def action_approve(self):
        for request in self:
            steps = request.approval_ids.filtered(
                lambda step: (
                    step.cycle == request.approval_cycle and step.state != "void"
                )
            )
            if not steps:
                super(OperationRequest, request).action_approve()
                continue
            request.check_access("write")
            request._lock()
            if request.state != "submitted" or request.requester_id == self.env.user:
                raise UserError(
                    _("Only an independent approver may approve a submitted request.")
                )
            pending = steps.filtered(lambda step: step.state == "pending")[:1]
            if not pending:
                raise UserError(_("All approval tiers have already been completed."))
            if not self.env.su and pending.group_id not in self.env.user.all_group_ids:
                raise AccessError(
                    _("The next approval tier requires its designated role.")
                )
            if (
                self.env.user
                in steps.filtered(lambda step: step.state == "approved").approver_id
            ):
                raise UserError(_("Each approval tier requires a different approver."))
            pending._record_decision(
                {
                    "state": "approved",
                    "approver_id": self.env.uid,
                    "approved_at": fields.Datetime.now(),
                }
            )
            request.message_post(body=_("Approval tier completed: %s", pending.name))
            if not steps.filtered(lambda step: step.state == "pending"):
                request._workflow_write(
                    {
                        "state": "approved",
                        "approver_id": self.env.uid,
                        "approved_at": fields.Datetime.now(),
                    }
                )
        return True

    def action_return_to_draft(self):
        result = super().action_return_to_draft()
        self.approval_ids.filtered(
            lambda step: step.state == "pending"
        )._record_decision({"state": "void"})
        return result

    def _order_creation_values(self):
        values = super()._order_creation_values()
        if not self.line_ids:
            return values
        return [dict(values[0], request_line_id=line.id) for line in self.line_ids]

    def _is_target_completed(self):
        self.ensure_one()
        completed = self.order_ids.filtered(
            lambda order: order.state in ("completed", "closed")
        )
        if self.line_ids:
            return all(
                sum(
                    completed.filtered(
                        lambda order: order.request_line_id == line
                    ).mapped("completed_quantity")
                )
                >= line.target_quantity
                for line in self.line_ids
            )
        return sum(completed.mapped("completed_quantity")) >= self.target_quantity


class OperationOrder(models.Model):
    _inherit = "equipment.operation.order"

    request_line_id = fields.Many2one(
        "equipment.operation.request.line",
        check_company=True,
        ondelete="restrict",
        copy=False,
    )
    operation_category_id = fields.Many2one(
        "maintenance.equipment.category", compute="_compute_dimensions", store=True
    )
    operation_uom_id = fields.Many2one(
        "uom.uom", compute="_compute_dimensions", store=True
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(
            set(vals) & {"operation_category_id", "operation_uom_id"} for vals in values
        ):
            raise AccessError(
                _("Work order dimensions are derived from its approved request.")
            )
        return values

    @api.depends(
        "request_id.category_id",
        "request_id.uom_id",
        "request_line_id.category_id",
        "request_line_id.uom_id",
    )
    def _compute_dimensions(self):
        for order in self:
            order.operation_category_id = (
                order.request_line_id.category_id or order.request_id.category_id
            )
            order.operation_uom_id = (
                order.request_line_id.uom_id or order.request_id.uom_id
            )

    @api.constrains("request_line_id", "request_id")
    def _check_line(self):
        for order in self:
            if order.request_id.line_ids and (
                not order.request_line_id
                or order.request_line_id.request_id != order.request_id
            ):
                raise ValidationError(
                    _("Choose a category line belonging to this request.")
                )
            if (
                order.request_line_id
                and order.request_line_id.request_id != order.request_id
            ):
                raise ValidationError(
                    _("Choose a category line belonging to this request.")
                )

    def write(self, vals):
        if set(vals) & {"request_line_id", "operation_category_id", "operation_uom_id"}:
            raise AccessError(_("Work order source lines are immutable."))
        return super().write(vals)

    def action_suggest_equipment(self):
        self.ensure_one()
        self._require_group("group_dispatcher")
        candidates = self.env["maintenance.equipment"].search(
            [
                ("company_id", "=", self.company_id.id),
                ("operation_enabled", "=", True),
                ("operation_state", "=", "available"),
                ("category_id", "=", self.operation_category_id.id),
                ("operation_location_id", "=", self.location_id.id),
            ],
            order="operating_capacity desc, id",
        )
        conflicts = (
            self.env["equipment.operation.assignment"]
            .sudo()
            .search(
                [
                    ("equipment_id", "in", candidates.ids),
                    ("state", "=", "reserved"),
                    ("planned_start", "<", self.planned_end),
                    ("planned_end", ">", self.planned_start),
                ]
            )
            .equipment_id.ids
        )
        maintenance = (
            self.env["maintenance.request"]
            .sudo()
            .search(
                [
                    ("equipment_id", "in", candidates.ids),
                    ("archive", "=", False),
                    ("stage_id.done", "=", False),
                    "|",
                    ("maintenance_type", "=", "corrective"),
                    "&",
                    ("schedule_date", "<", self.planned_end),
                    ("schedule_end", ">", self.planned_start),
                ]
            )
            .equipment_id.ids
        )
        eligible = candidates.filtered(
            lambda equipment: equipment.id not in set(conflicts + maintenance)
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Suggested Equipment"),
            "res_model": "maintenance.equipment",
            "view_mode": "kanban,list,form",
            "views": [
                (
                    self.env.ref(
                        "equipment_operations_management.view_equipment_kanban"
                    ).id,
                    "kanban",
                ),
                (
                    self.env.ref(
                        "equipment_operations_management.view_equipment_list"
                    ).id,
                    "list",
                ),
                (
                    self.env.ref(
                        "equipment_operations_management.view_equipment_form"
                    ).id,
                    "form",
                ),
            ],
            "domain": [("id", "in", eligible.ids)],
        }


class OperationType(models.Model):
    _inherit = "equipment.operation.type"

    roster_required = fields.Boolean(string="Require Approved Operator Shift")


class OperatorShift(models.Model):
    _name = "equipment.operation.operator.shift"
    _inherit = "equipment.operation.document"
    _description = "Approved Operator Roster"
    _order = "start, id"

    operator_id = fields.Many2one(
        "res.users", required=True, check_company=True, ondelete="restrict", index=True
    )
    start = fields.Datetime(required=True, index=True)
    end = fields.Datetime(required=True)
    overtime = fields.Boolean()
    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("cancelled", "Cancelled")],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    approver_id = fields.Many2one("res.users", readonly=True, copy=False)
    _period = models.Constraint(
        'CHECK("end" > start)', "Shift end must be later than start."
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(vals.get("approver_id") for vals in values):
            raise AccessError(_("Approval evidence is action-controlled."))
        return values

    def write(self, vals):
        if "approver_id" in vals:
            raise AccessError(_("Approval evidence is action-controlled."))
        return super().write(vals)

    def _lock_operator(self):
        ids = tuple(self.operator_id.sorted("id").ids) or (0,)
        self.env.cr.execute(
            "SELECT id FROM res_users WHERE id IN %s ORDER BY id FOR NO KEY UPDATE",
            (ids,),
        )
        self.env.cr.execute(
            "UPDATE res_users SET equipment_lock_revision = equipment_lock_revision + 1 WHERE id IN %s",
            (ids,),
        )

    def action_approve(self):
        self._require_group("group_supervisor")
        self._lock()
        self._lock_operator()
        for shift in self:
            if (
                shift.state != "draft"
                or shift.operator_id == self.env.user
                or shift.create_uid == self.env.user
            ):
                raise UserError(_("A shift requires independent supervisor approval."))
            if (
                not shift.operator_id.active
                or shift.operator_id.share
                or shift.company_id not in shift.operator_id.company_ids
            ):
                raise ValidationError(
                    _("The operator must be an active internal user in this company.")
                )
            if self.sudo().search_count(
                [
                    ("operator_id", "=", shift.operator_id.id),
                    ("state", "=", "approved"),
                    ("start", "<", shift.end),
                    ("end", ">", shift.start),
                ],
                limit=1,
            ):
                raise ValidationError(
                    _("The operator already has an overlapping approved shift.")
                )
            shift._workflow_write({"state": "approved", "approver_id": self.env.uid})
        return True

    def action_cancel(self):
        self._require_group("group_supervisor")
        self._lock_operator()
        for shift in self:
            if (
                self.env["equipment.operation.assignment"]
                .sudo()
                .search_count(
                    [
                        ("operator_id", "=", shift.operator_id.id),
                        ("state", "=", "reserved"),
                        ("planned_start", "<", shift.end),
                        ("planned_end", ">", shift.start),
                    ],
                    limit=1,
                )
            ):
                raise UserError(
                    _("Release overlapping assignments before cancelling the shift.")
                )
        return self._transition("cancelled", {"draft", "approved"}, "group_supervisor")


class Assignment(models.Model):
    _inherit = "equipment.operation.assignment"

    def _validate_reservation(self):
        self.order_id.request_id._lock()
        result = super()._validate_reservation()
        for assignment in self:
            request = assignment.order_id.request_id
            line = assignment.order_id.request_line_id
            limit = line.equipment_count if line else request.requested_equipment_count
            reservations = self.sudo().search(
                [
                    ("order_id.request_id", "=", request.id),
                    ("order_id.request_line_id", "=", line.id),
                    ("state", "=", "reserved"),
                    ("planned_start", "<", assignment.planned_end),
                    ("planned_end", ">", assignment.planned_start),
                ]
            )
            events = []
            for reservation in reservations:
                events += [
                    (max(reservation.planned_start, assignment.planned_start), 1),
                    (min(reservation.planned_end, assignment.planned_end), -1),
                ]
            count = 0
            for instant, delta in sorted(events):
                count += delta
                if count > limit:
                    raise ValidationError(
                        _(
                            "Concurrent equipment assignments exceed the approved request quantity."
                        )
                    )
            if assignment.order_id.operation_type_id.roster_required and not self.env[
                "equipment.operation.operator.shift"
            ].sudo().search_count(
                [
                    ("operator_id", "=", assignment.operator_id.id),
                    ("company_id", "=", assignment.company_id.id),
                    ("location_id", "=", assignment.location_id.id),
                    ("state", "=", "approved"),
                    ("start", "<=", assignment.planned_start),
                    ("end", ">=", assignment.planned_end),
                ],
                limit=1,
            ):
                raise ValidationError(
                    _(
                        "An approved operator shift must cover the full assignment at this site."
                    )
                )
        return result
