from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
import pytz


EQUIPMENT_STATES = [
    ("available", "Available"),
    ("reserved", "Reserved"),
    ("preparing", "Preparing"),
    ("operating", "Operating"),
    ("standby", "Standby"),
    ("paused", "Paused"),
    ("inspection", "Under Inspection"),
    ("maintenance", "Under Maintenance"),
    ("broken", "Broken Down"),
    ("out_of_service", "Out of Service"),
    ("disposed", "Disposed"),
]


class EquipmentLocation(models.Model):
    _name = "equipment.operation.location"
    _inherit = ["equipment.operation.mixin"]
    _description = "Equipment Operating Location"
    _order = "name, id"
    _parent_store = True

    parent_path = fields.Char(index=True)

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True)
    active = fields.Boolean(default=True)
    parent_id = fields.Many2one(
        "equipment.operation.location", check_company=True, ondelete="restrict"
    )
    kind = fields.Selection(
        [
            ("branch", "Branch"),
            ("port", "Port"),
            ("factory", "Factory"),
            ("temporary", "Temporary Storage"),
            ("warehouse", "Warehouse"),
            ("yard", "Yard"),
            ("project", "Project"),
            ("customer", "Customer Site"),
            ("workshop", "Workshop"),
            ("other", "Other"),
        ],
        required=True,
        default="yard",
    )
    responsible_id = fields.Many2one("res.users", check_company=True)
    timezone = fields.Selection(
        [(zone, zone) for zone in pytz.all_timezones], required=True, default="UTC"
    )
    _code_unique = models.UniqueIndex(
        "(company_id, upper(btrim(code)))",
        lambda env, diagnostics: env._("Location code must be unique per company, ignoring case and surrounding spaces.")
    )

    _code_nonblank = models.Constraint("CHECK(length(btrim(code)) > 0)", "Location code cannot be blank.")

    @api.constrains("parent_id")
    def _check_parent(self):
        if self._has_cycle():
            raise ValidationError(_("Operating locations cannot form a cycle."))


class EquipmentOperationType(models.Model):
    _name = "equipment.operation.type"
    _inherit = ["equipment.operation.mixin"]
    _description = "Equipment Operation Type"
    _order = "name, id"

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    category_ids = fields.Many2many(
        "maintenance.equipment.category", check_company=True
    )
    qualification_required = fields.Boolean(default=True)


class EquipmentCategory(models.Model):
    _inherit = "maintenance.equipment.category"

    operation_parent_id = fields.Many2one(
        "maintenance.equipment.category", check_company=True, ondelete="restrict"
    )
    operation_uom_id = fields.Many2one("uom.uom", string="Operating Unit")
    standard_productivity = fields.Float(string="Standard Quantity per Productive Hour")
    standard_fuel_rate = fields.Float(string="Standard Fuel per Operating Hour")

    @api.constrains("operation_parent_id")
    def _check_operation_parent(self):
        if self._has_cycle("operation_parent_id"):
            raise ValidationError(_("Equipment categories cannot form a cycle."))


class Equipment(models.Model):
    _inherit = ["maintenance.equipment", "equipment.operation.mixin"]
    _name = "maintenance.equipment"

    operation_enabled = fields.Boolean(
        string="Managed in Operations", default=False, tracking=True
    )
    company_id = fields.Many2one(
        "res.company", required=False, default=lambda self: self.env.company
    )
    operation_code = fields.Char(copy=False, tracking=True, index=True)
    operation_image = fields.Image(max_width=1024, max_height=1024)
    operation_location_id = fields.Many2one(
        "equipment.operation.location",
        check_company=True,
        tracking=True,
        ondelete="restrict",
    )
    operation_state = fields.Selection(
        EQUIPMENT_STATES, required=True, default="available", copy=False, tracking=True
    )
    ownership = fields.Selection(
        [("owned", "Owned"), ("rented", "Rented In"), ("contractor", "Contractor")],
        default="owned",
        required=True,
        tracking=True,
    )
    manufacturer_id = fields.Many2one("res.partner", check_company=True)
    chassis_number = fields.Char()
    manufacturing_year = fields.Integer()
    commissioning_date = fields.Date()
    operating_capacity = fields.Float()
    maximum_load = fields.Float()
    standard_daily_hours = fields.Float(default=8)
    lock_revision = fields.Integer(default=0, readonly=True, copy=False)
    meter_ids = fields.One2many("equipment.operation.meter", "equipment_id")
    primary_operation_meter_id = fields.Many2one(
        "equipment.operation.meter",
        check_company=True,
        string="Primary Operating Meter",
        ondelete="restrict",
    )
    primary_operation_meter_value = fields.Float(
        related="primary_operation_meter_id.current_value",
        string="Primary Meter Reading",
    )
    primary_operation_meter_uom_id = fields.Many2one(
        related="primary_operation_meter_id.uom_id", string="Meter Unit"
    )
    operation_use = fields.Selection(
        [
            ("internal", "Internal Use"),
            ("service", "Customer Services"),
            ("rental_out", "Rented Out"),
        ],
        default="internal",
        required=True,
        tracking=True,
    )
    operation_qr_url = fields.Char(
        compute="_compute_qr_url", string="Equipment QR Link"
    )
    approved_operating_hours = fields.Float(
        compute="_compute_operation_summary",
        string="Approved Operating Hours",
        groups="equipment_operations_management.group_requester",
    )
    active_operation_order_id = fields.Many2one(
        "equipment.operation.order",
        compute="_compute_operation_summary",
        string="Active Work Order",
        groups="equipment_operations_management.group_requester",
    )
    current_operation_operator_id = fields.Many2one(
        "res.users",
        compute="_compute_operation_summary",
        string="Current Operator",
        groups="equipment_operations_management.group_requester",
    )

    @api.depends_context("uid", "allowed_company_ids")
    @api.depends("operation_card_log_ids.state", "operation_card_log_ids.operating_hours",
                 "operation_card_log_ids.actual_start", "operation_card_log_ids.operator_id")
    def _compute_operation_summary(self):
        totals = dict(
            self.env["equipment.operation.log"]._read_group(
                [("equipment_id", "in", self.ids), ("state", "=", "approved")],
                ["equipment_id"],
                ["operating_hours:sum"],
            )
        )
        active = self.env["equipment.operation.log"].search(
            [("equipment_id", "in", self.ids), ("state", "in", ["running", "paused"])],
            order="actual_start desc, id desc",
        )
        by_equipment = {}
        for log in active:
            by_equipment.setdefault(log.equipment_id.id, log)
        for equipment in self:
            log = by_equipment.get(equipment.id)
            equipment.approved_operating_hours = totals.get(equipment, 0)
            equipment.active_operation_order_id = log.order_id if log else False
            equipment.current_operation_operator_id = log.operator_id if log else False

    def _compute_qr_url(self):
        action = self.env.ref("equipment_operations_management.action_equipment")
        for equipment in self:
            equipment.operation_qr_url = (
                f"{equipment.get_base_url()}/odoo/action-{action.id}/{equipment.id}"
                if equipment.operation_enabled and equipment.id
                else False
            )

    @api.constrains("primary_operation_meter_id")
    def _check_primary_meter(self):
        for equipment in self:
            if (
                equipment.primary_operation_meter_id
                and equipment.primary_operation_meter_id.equipment_id != equipment
            ):
                raise ValidationError(
                    _("The primary meter must belong to this equipment.")
                )

    _code_unique = models.UniqueIndex(
        "(coalesce(company_id, 0), upper(btrim(operation_code))) WHERE operation_code IS NOT NULL",
        lambda env, diagnostics: env._("Equipment code must be unique per company, ignoring case and surrounding spaces."),
    )
    _operation_code_nonblank = models.Constraint(
        "CHECK(operation_code IS NULL OR length(btrim(operation_code)) > 0)",
        "Equipment code cannot be blank.",
    )
    _hours_positive = models.Constraint(
        "CHECK(standard_daily_hours >= 0 AND standard_daily_hours <= 24)",
        "Daily hours must be between zero and 24.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if vals.get("operation_state") != "available":
                raise ValidationError(_("New equipment must start as available."))
        return values

    def write(self, vals):
        if "operation_state" in vals:
            raise AccessError(
                _("Use the controlled status action to change equipment status.")
            )
        if (
            set(vals)
            & {
                "company_id",
                "category_id",
                "operation_location_id",
                "operation_enabled",
            }
            and "equipment.operation.assignment" in self.env
        ):
            # The boolean existence check must include reservations hidden by site rules.
            if (
                self.env["equipment.operation.assignment"]
                .sudo()
                .search_count(
                    [
                        ("equipment_id", "in", self.ids),
                        ("state", "=", "reserved"),
                    ],
                    limit=1,
                )
            ):
                raise UserError(
                    _(
                        "Release equipment reservations before changing its company, category or site."
                    )
                )
        return super().write(vals)

    @api.constrains(
        "operation_enabled",
        "company_id",
        "operation_code",
        "category_id",
        "operation_location_id",
    )
    def _check_operation_setup(self):
        for equipment in self:
            if equipment.operation_enabled and not (
                equipment.company_id
                and equipment.operation_code
                and equipment.category_id
                and equipment.operation_location_id
            ):
                raise ValidationError(
                    _(
                        "Managed equipment requires a company, code, category and operating location."
                    )
                )
            if (
                equipment.category_id.company_id
                and equipment.category_id.company_id != equipment.company_id
            ):
                raise ValidationError(
                    _("Equipment category must belong to the equipment company.")
                )

    def _set_operation_state(self, state):
        return super().write({"operation_state": state})

    def action_set_operation_state(self, state):
        self._require_group("group_manager")
        if state not in dict(EQUIPMENT_STATES):
            raise ValidationError(_("Unknown equipment state."))
        self._lock()
        for equipment in self:
            if equipment.operation_state == "disposed":
                raise UserError(_("Disposed equipment cannot be returned to service."))
            if state in ("reserved", "preparing", "operating", "paused", "standby"):
                raise UserError(
                    _("Execution states are controlled by dispatch and operating logs.")
                )
        return self._set_operation_state(state)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_managed(self):
        if any(equipment.operation_enabled for equipment in self):
            raise UserError(
                _(
                    "Archive managed equipment instead of deleting its operational history."
                )
            )

    def action_mark_available(self):
        return self.action_set_operation_state("available")

    def action_mark_broken(self):
        return self.action_set_operation_state("broken")

    def _open_operation_records(self, model):
        self.ensure_one()
        self.check_access("read")
        links = self._operation_record_links()
        if model not in links or model not in self.env:
            raise AccessError(_("Unsupported equipment operation link."))
        self.env[model].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "res_model": model,
            "view_mode": "list,form",
            "domain": [(links[model], "=", self.id)],
        }

    def _operation_record_links(self):
        return {
            "equipment.operation.order": "assignment_ids.equipment_id",
            "equipment.operation.log": "equipment_id",
            "equipment.operation.meter": "equipment_id",
            "equipment.operation.transfer": "equipment_id",
        }

    def action_open_orders(self):
        return self._open_operation_records("equipment.operation.order")

    def action_open_logs(self):
        return self._open_operation_records("equipment.operation.log")

    def action_open_meters(self):
        return self._open_operation_records("equipment.operation.meter")

    def action_open_transfers(self):
        return self._open_operation_records("equipment.operation.transfer")
