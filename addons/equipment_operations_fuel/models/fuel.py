from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class FuelCategory(models.Model):
    _inherit = "maintenance.equipment.category"

    standard_fuel_product_id = fields.Many2one(
        "product.product",
        check_company=True,
        help="Standard rate uses this product stock unit per operating hour.",
    )
    fuel_variance_threshold = fields.Float(
        string="Fuel Variance Alert Threshold (%)", default=0
    )
    _variance_threshold = models.Constraint(
        "CHECK(fuel_variance_threshold >= 0)",
        "Fuel variance threshold cannot be negative.",
    )


class FuelRequest(models.Model):
    _name = "equipment.operation.fuel.request"
    _inherit = ["equipment.operation.document"]
    _description = "Equipment Fuel Issue Authorization"

    name = fields.Char(string="Request Number")

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("transfer", "Stock Transfer Created"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        readonly=True,
        default="draft",
        tracking=True,
    )
    order_id = fields.Many2one(
        "equipment.operation.order",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    product_id = fields.Many2one(
        "product.product", required=True, check_company=True, ondelete="restrict"
    )
    uom_id = fields.Many2one(related="product_id.uom_id", store=True)
    quantity = fields.Float(required=True, aggregator=False)
    meter_reading_id = fields.Many2one(
        "equipment.operation.meter.reading", check_company=True, ondelete="restrict"
    )
    requester_id = fields.Many2one(
        "res.users", required=True, default=lambda self: self.env.user, readonly=True
    )
    approver_id = fields.Many2one("res.users", readonly=True, copy=False)
    picking_type_id = fields.Many2one(
        "stock.picking.type", required=True, check_company=True
    )
    source_location_id = fields.Many2one(
        "stock.location", required=True, check_company=True
    )
    destination_location_id = fields.Many2one(
        "stock.location", required=True, check_company=True
    )
    picking_id = fields.Many2one(
        "stock.picking", readonly=True, copy=False, check_company=True
    )
    issued_quantity = fields.Float(
        compute="_compute_issued", store=True, aggregator=False
    )
    returned_quantity = fields.Float(
        compute="_compute_issued", store=True, aggregator=False
    )
    net_issued_quantity = fields.Float(
        compute="_compute_issued", store=True, aggregator=False
    )
    fuel_move_ids = fields.One2many(
        "stock.move", "equipment_fuel_root_request_id", readonly=True
    )
    _quantity = models.Constraint(
        "CHECK(quantity > 0)", "Fuel quantity must be positive."
    )
    _picking_unique = models.Constraint(
        "UNIQUE(picking_id)",
        "A stock transfer can fulfill only one fuel authorization.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if not self.env.su and vals["requester_id"] != self.env.uid:
                raise AccessError(_("Fuel requests must be created in your own name."))
            if vals.get("picking_id") or vals.get("approver_id"):
                raise AccessError(
                    _("Fuel issue and approval evidence is action-controlled.")
                )
        return values

    @api.depends(
        "fuel_move_ids.state",
        "fuel_move_ids.quantity",
        "fuel_move_ids.product_uom",
        "fuel_move_ids.equipment_fuel_direction",
    )
    def _compute_issued(self):
        for request in self:
            moves = request.fuel_move_ids.filtered(
                lambda move: (
                    move.state == "done" and move.product_id == request.product_id
                )
            )
            request.issued_quantity = sum(
                move.product_uom._compute_quantity(move.quantity, request.uom_id)
                for move in moves
                if move.equipment_fuel_direction == 1
            )
            request.returned_quantity = sum(
                move.product_uom._compute_quantity(move.quantity, request.uom_id)
                for move in moves
                if move.equipment_fuel_direction == -1
            )
            request.net_issued_quantity = (
                request.issued_quantity - request.returned_quantity
            )

    @api.constrains(
        "order_id",
        "equipment_id",
        "location_id",
        "product_id",
        "source_location_id",
        "destination_location_id",
        "meter_reading_id",
    )
    def _check_reference(self):
        for request in self:
            if (
                request.meter_reading_id
                and request.meter_reading_id.meter_id.equipment_id
                != request.equipment_id
            ):
                raise ValidationError(
                    _("Fuel meter evidence must belong to the authorized equipment.")
                )
            if (
                request.order_id.state == "cancelled"
                or request.equipment_id
                not in request.order_id.assignment_ids.equipment_id
            ):
                raise ValidationError(
                    _("Fuel requires a valid work order assignment for this equipment.")
                )
            if request.location_id != request.order_id.location_id:
                raise ValidationError(
                    _("Fuel authorization must use its work order location.")
                )
            if request.product_id.type != "consu":
                raise ValidationError(_("Fuel issues require a goods product."))
            if (
                request.source_location_id.usage != "internal"
                or request.destination_location_id.usage
                not in ("internal", "production")
            ):
                raise ValidationError(
                    _(
                        "Issue from an internal store to an approved tank or consumption location."
                    )
                )
            if request.source_location_id == request.destination_location_id:
                raise ValidationError(_("Fuel source and destination must differ."))

    def write(self, vals):
        if set(vals) & {"requester_id", "approver_id", "picking_id"}:
            raise AccessError(_("Fuel approval and transfer references are protected."))
        return super().write(vals)

    def action_submit(self):
        return self._transition("submitted", {"draft"}, "group_requester")

    def action_approve(self):
        self._require_group("group_supervisor")
        self._lock()
        if any(r.state != "submitted" or r.requester_id == self.env.user for r in self):
            raise UserError(
                _("An independent supervisor must approve a submitted fuel request.")
            )
        return self._workflow_write({"state": "approved", "approver_id": self.env.uid})

    def action_create_transfer(self):
        self.ensure_one()
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_fuel.group_fuel_officer"
        ):
            raise AccessError(_("Only fuel officers can create fuel transfers."))
        self._lock()
        if not self.picking_id:
            if self.state != "approved":
                raise UserError(_("Approve the fuel request before issuing stock."))
            picking = self.env["stock.picking"].create(
                {
                    "company_id": self.company_id.id,
                    "picking_type_id": self.picking_type_id.id,
                    "location_id": self.source_location_id.id,
                    "location_dest_id": self.destination_location_id.id,
                    "origin": self.name,
                    "move_ids": [
                        fields.Command.create(
                            {
                                "product_id": self.product_id.id,
                                "product_uom_qty": self.quantity,
                                "product_uom": self.uom_id.id,
                                "company_id": self.company_id.id,
                                "location_id": self.source_location_id.id,
                                "location_dest_id": self.destination_location_id.id,
                                "equipment_fuel_request_id": self.id,
                            }
                        )
                    ],
                }
            )
            self._workflow_write({"state": "transfer", "picking_id": picking.id})
            picking.action_confirm()
        return {
            "type": "ir.actions.act_window",
            "res_model": "stock.picking",
            "res_id": self.picking_id.id,
            "view_mode": "form",
        }

    def action_cancel(self):
        if self.picking_id:
            raise UserError(
                _(
                    "Use native stock cancellation or return procedures for an issued transfer."
                )
            )
        return self._transition(
            "cancelled", {"draft", "submitted", "approved"}, "group_supervisor"
        )


class FuelConsumption(models.Model):
    _name = "equipment.operation.fuel.log"
    _inherit = ["equipment.operation.document"]
    _description = "Measured Fuel and Energy Consumption"

    def _check_measurement_actor(self, logs):
        logs.check_access("read")
        privileged = (
            self.env.su
            or self.env.user.has_group("equipment_operations_fuel.group_fuel_officer")
            or self.env.user.has_group(
                "equipment_operations_management.group_supervisor"
            )
        )
        if not privileged and any(log.operator_id != self.env.user for log in logs):
            raise AccessError(_("Record energy only for your assigned operating log."))

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(set(vals) & {'rate', 'rate_defined', 'variance_defined', 'variance_percent', 'excess_consumption'} for vals in values):
            raise AccessError(_('Consumption rates and variance are computed from measurement and operating evidence.'))
        self._check_measurement_actor(
            self.env["equipment.operation.log"].browse(
                [v["operation_log_id"] for v in values if v.get("operation_log_id")]
            )
        )
        return values

    def write(self, vals):
        if set(vals) & {'rate', 'rate_defined', 'variance_defined', 'variance_percent', 'excess_consumption'}:
            raise AccessError(_('Consumption rates and variance are computed from measurement and operating evidence.'))
        logs = self.operation_log_id
        if vals.get("operation_log_id"):
            logs |= self.env["equipment.operation.log"].browse(vals["operation_log_id"])
        self._check_measurement_actor(logs)
        return super().write(vals)

    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved")],
        required=True,
        readonly=True,
        default="draft",
        tracking=True,
    )
    operation_log_id = fields.Many2one(
        "equipment.operation.log",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    equipment_id = fields.Many2one(related="operation_log_id.equipment_id", store=True)
    product_id = fields.Many2one(
        "product.product", required=True, check_company=True, ondelete="restrict"
    )
    energy_kind = fields.Selection(
        [
            ("fuel", "Fuel"),
            ("electricity", "Electricity"),
            ("battery", "Battery Energy"),
        ],
        default="fuel",
        required=True,
    )
    uom_id = fields.Many2one(related="product_id.uom_id", store=True)
    measured_quantity = fields.Float(required=True, aggregator=False)
    evidence_reference = fields.Char(required=True, copy=False)
    measured_at = fields.Datetime(required=True, default=fields.Datetime.now)
    rate = fields.Float(compute="_compute_rate", store=True, aggregator=False)
    rate_defined = fields.Boolean(compute="_compute_rate", store=True)
    excess_consumption = fields.Boolean(compute="_compute_rate", store=True)
    variance_defined = fields.Boolean(compute="_compute_rate", store=True)
    variance_percent = fields.Float(
        compute="_compute_rate", store=True, aggregator=False
    )
    _quantity = models.Constraint(
        "CHECK(measured_quantity >= 0)", "Measured energy cannot be negative."
    )
    _evidence_unique = models.Constraint(
        "UNIQUE(company_id, evidence_reference)",
        "This consumption evidence has already been recorded.",
    )

    @api.depends(
        "measured_quantity",
        "operation_log_id.operating_hours",
        "product_id",
        "equipment_id.category_id.standard_fuel_product_id",
        "equipment_id.category_id.standard_fuel_rate",
        "equipment_id.category_id.fuel_variance_threshold",
    )
    def _compute_rate(self):
        for record in self:
            record.rate_defined = record.operation_log_id.operating_hours > 0
            record.rate = (
                record.measured_quantity / record.operation_log_id.operating_hours
                if record.rate_defined
                else 0
            )
            category = record.equipment_id.category_id
            comparable = (
                record.rate_defined
                and record.product_id == category.standard_fuel_product_id
                and category.standard_fuel_rate > 0
            )
            record.variance_defined = bool(comparable)
            record.variance_percent = (
                (record.rate / category.standard_fuel_rate - 1) * 100
                if comparable
                else 0
            )
            record.excess_consumption = (
                comparable
                and record.variance_percent > category.fuel_variance_threshold
            )

    @api.constrains("operation_log_id", "location_id")
    def _check_log(self):
        for record in self:
            if record.operation_log_id.location_id != record.location_id:
                raise ValidationError(
                    _("Consumption location must match its operating log.")
                )

    def action_approve(self):
        self._require_group("group_supervisor")
        if any(record.operation_log_id.state != "approved" for record in self):
            raise UserError(
                _("Approve the operating log before its consumption measurement.")
            )
        result = self._transition("approved", {"draft"}, "group_supervisor")
        for record in self.filtered("excess_consumption"):
            record.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=self.env.uid,
                summary=_("Review measured fuel consumption above standard"),
            )
        return result


class StockMove(models.Model):
    _inherit = "stock.move"

    equipment_fuel_request_id = fields.Many2one(
        "equipment.operation.fuel.request",
        check_company=True,
        ondelete="restrict",
        copy=False,
        index=True,
    )
    equipment_fuel_root_request_id = fields.Many2one(
        "equipment.operation.fuel.request",
        compute="_compute_fuel_root",
        store=True,
        recursive=True,
        index=True,
    )
    equipment_fuel_direction = fields.Integer(
        compute="_compute_fuel_root", store=True, recursive=True
    )

    @api.depends(
        "equipment_fuel_request_id",
        "origin_returned_move_id.equipment_fuel_root_request_id",
        "origin_returned_move_id.equipment_fuel_direction",
    )
    def _compute_fuel_root(self):
        for move in self:
            move.equipment_fuel_root_request_id = (
                move.equipment_fuel_request_id
                or move.origin_returned_move_id.equipment_fuel_root_request_id
            )
            move.equipment_fuel_direction = (
                1
                if move.equipment_fuel_request_id
                else -move.origin_returned_move_id.equipment_fuel_direction
                if move.origin_returned_move_id
                else 0
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if set(vals) & {
                "equipment_fuel_root_request_id",
                "equipment_fuel_direction",
            }:
                raise AccessError(
                    _("Fuel movement lineage is derived from native stock returns.")
                )
            if (
                vals.get("equipment_fuel_request_id")
                and not self.env.su
                and not self.env.user.has_group(
                    "equipment_operations_fuel.group_fuel_officer"
                )
            ):
                raise AccessError(
                    _("Only fuel officers can attach fuel stock authorizations.")
                )
        return values

    def write(self, vals):
        if set(vals) & {"equipment_fuel_root_request_id", "equipment_fuel_direction"}:
            raise AccessError(
                _("Fuel movement lineage is derived from native stock returns.")
            )
        if "equipment_fuel_request_id" in vals and any(
            move.equipment_fuel_request_id for move in self
        ):
            raise AccessError(_("Retain the original fuel stock authorization."))
        if "origin_returned_move_id" in vals and self.filtered(
            "equipment_fuel_root_request_id"
        ):
            raise AccessError(_("Retain native fuel return lineage."))
        return super().write(vals)

    def _prepare_move_split_vals(self, qty):
        vals = super()._prepare_move_split_vals(qty)
        if self.equipment_fuel_request_id:
            vals["equipment_fuel_request_id"] = self.equipment_fuel_request_id.id
        return vals

    def _prepare_merge_moves_distinct_fields(self):
        return super()._prepare_merge_moves_distinct_fields() + [
            "equipment_fuel_request_id"
        ]

    def _fuel_picking_belongs(self, request):
        self.ensure_one()
        picking = self.picking_id
        while picking and picking != request.picking_id:
            picking = picking.backorder_id
        return bool(picking)

    @api.constrains(
        "equipment_fuel_request_id",
        "product_id",
        "location_id",
        "location_dest_id",
        "company_id",
        "quantity",
        "state",
    )
    def _check_equipment_fuel(self):
        for move in self.filtered("equipment_fuel_request_id"):
            request = move.equipment_fuel_request_id
            if (
                move.product_id != request.product_id
                or move.location_id != request.source_location_id
                or move.location_dest_id != request.destination_location_id
            ):
                raise ValidationError(
                    _(
                        "Fuel stock movement must match the approved product and locations."
                    )
                )
            if (
                move.state != "cancel"
                and request.picking_id
                and not move._fuel_picking_belongs(request)
            ):
                raise ValidationError(_("Fuel movement belongs to another transfer."))

    def _action_done(self, cancel_backorder=False):
        requests = self.equipment_fuel_root_request_id
        if not requests:
            return super()._action_done(cancel_backorder=cancel_backorder)
        requests._lock()
        for move in self.filtered("equipment_fuel_request_id"):
            request = move.equipment_fuel_request_id
            if request.state != "transfer" or not move._fuel_picking_belongs(request):
                raise ValidationError(
                    _("Fuel movement requires its authorized transfer.")
                )
        for move in self.filtered(
            lambda item: (
                item.equipment_fuel_root_request_id and item.origin_returned_move_id
            )
        ):
            origin = move.origin_returned_move_id
            if (
                origin.state != "done"
                or move.product_id != origin.product_id
                or move.location_id != origin.location_dest_id
                or move.location_dest_id != origin.location_id
            ):
                raise ValidationError(
                    _(
                        "Fuel returns must reverse the completed source movement's product and locations."
                    )
                )
        result = super()._action_done(cancel_backorder=cancel_backorder)
        for origin in self.filtered(
            "equipment_fuel_root_request_id"
        ).origin_returned_move_id:
            returned = sum(
                move.product_uom._compute_quantity(move.quantity, origin.product_uom)
                for move in origin.returned_move_ids
                if move.state == "done"
            )
            if returned > origin.quantity + origin.product_uom.rounding / 2:
                raise ValidationError(
                    _("Fuel returns cannot exceed the completed source quantity.")
                )
        for request in requests:
            if (
                request.net_issued_quantity
                > request.quantity + request.uom_id.rounding / 2
                or request.net_issued_quantity < -request.uom_id.rounding / 2
            ):
                raise ValidationError(
                    _(
                        "Net fuel issue must remain between zero and the approved quantity."
                    )
                )
        return result
