from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError, UserError

_REPLACEMENT_TOKEN = object()


def _validate_meter_equipment(values, meter):
    """Validate supplied source aliases without allowing write-through to a meter."""
    if not meter:
        raise ValidationError(_("Select an equipment meter before recording this operation."))
    meter.ensure_one()
    meter.check_access("read")
    if "equipment_id" in values and values["equipment_id"] != meter.equipment_id.id:
        raise ValidationError(_("The meter and its equipment must match. Select the meter belonging to this equipment."))
    values.pop("equipment_id", None)



class EquipmentMeter(models.Model):
    _name = "equipment.operation.meter"
    _inherit = ["equipment.operation.mixin", "mail.thread"]
    _description = "Equipment Meter"
    _order = "equipment_id, name, id"
    _rec_names_search = ["name", "equipment_id.name", "equipment_id.operation_code"]

    @api.depends("name", "equipment_id.name", "equipment_id.operation_code")
    def _compute_display_name(self):
        for meter in self:
            equipment = meter.equipment_id
            code = ("[" + equipment.operation_code + "] ") if equipment.operation_code else ""
            meter.display_name = "%s%s — %s" % (code, equipment.name or "", meter.name or "")

    name = fields.Char(required=True)
    equipment_id = fields.Many2one(
        "maintenance.equipment",
        required=True,
        check_company=True,
        ondelete="restrict",
        index=True,
    )
    location_id = fields.Many2one(
        related="equipment_id.operation_location_id", store=True
    )
    kind = fields.Selection(
        [
            ("engine", "Engine Hours"),
            ("operation", "Operating Hours"),
            ("distance", "Distance"),
            ("cycle", "Cycles"),
            ("production", "Production"),
            ("other", "Other"),
        ],
        required=True,
        default="engine",
    )
    uom_id = fields.Many2one("uom.uom", required=True)
    active = fields.Boolean(default=True, tracking=True)
    replacement_reason = fields.Text()
    replaces_id = fields.Many2one(
        "equipment.operation.meter", check_company=True, ondelete="restrict"
    )
    lock_revision = fields.Integer(default=0, readonly=True, copy=False)
    reading_ids = fields.One2many("equipment.operation.meter.reading", "meter_id")
    current_value = fields.Float(compute="_compute_current")

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if (
            any(vals.get("replaces_id") for vals in values)
            and self.env.context.get("_equipment_meter_replacement")
            is not _REPLACEMENT_TOKEN
        ):
            raise AccessError(
                _(
                    "Replace a meter through an independently approved replacement document."
                )
            )
        return values

    def _after_replacement(self, new_meter, document):
        return True

    def _compute_current(self):
        latest = dict(
            self.env["equipment.operation.meter.reading"]._read_group(
                [("meter_id", "in", self.ids)], ["meter_id"], ["effective_value:max"]
            )
        )
        for meter in self:
            meter.current_value = latest.get(meter, 0)

    @api.constrains("replaces_id", "equipment_id", "replacement_reason")
    def _check_replacement(self):
        if self._has_cycle("replaces_id"):
            raise ValidationError(_("Meter replacement chain cannot contain a cycle."))
        for meter in self:
            if meter.replaces_id and (
                meter.replaces_id.equipment_id != meter.equipment_id
                or not meter.replacement_reason
            ):
                raise ValidationError(
                    _(
                        "A replacement requires the same equipment and a documented reason."
                    )
                )

    def write(self, vals):
        if "equipment_id" in vals and any(meter.equipment_id.id != vals["equipment_id"] for meter in self):
            raise UserError(_("A meter cannot be moved to another equipment. Create a meter for that equipment instead."))
        if "replaces_id" in vals:
            raise AccessError(_("Meter replacement links are created only by approved replacement documents."))
        if vals.get("active") is False and any(
            meter.equipment_id.primary_operation_meter_id == meter for meter in self
        ):
            raise UserError(
                _(
                    "Choose a new primary meter or approve its replacement before archiving it."
                )
            )
        if set(vals) & {"equipment_id", "company_id", "uom_id", "kind", "replaces_id"}:
            if self.env["equipment.operation.meter.reading"].search_count(
                [("meter_id", "in", self.ids)], limit=1
            ):
                raise UserError(
                    _(
                        "A meter with readings cannot be redefined. Create a replacement meter."
                    )
                )
        return super().write(vals)


class EquipmentMeterReading(models.Model):
    _name = "equipment.operation.meter.reading"
    _inherit = ["equipment.operation.mixin"]
    _description = "Immutable Equipment Meter Reading"
    _order = "date desc, id desc"
    _rec_name = "date"

    meter_id = fields.Many2one(
        "equipment.operation.meter",
        required=True,
        check_company=True,
        ondelete="restrict",
        index=True,
    )
    equipment_id = fields.Many2one(
        related="meter_id.equipment_id", store=True, index=True, string="Equipment")
    location_id = fields.Many2one(related="meter_id.location_id", store=True)
    date = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    value = fields.Float(required=True, digits=(16, 3))
    source = fields.Selection(
        [("manual", "Manual"), ("operation", "Operating Log"), ("import", "Import")],
        required=True,
        default="manual",
    )
    note = fields.Text()
    correction_ids = fields.One2many(
        "equipment.operation.meter.correction", "reading_id", readonly=True
    )
    effective_value = fields.Float(
        compute="_compute_effective", store=True, digits=(16, 3)
    )

    @api.depends("value", "correction_ids.state", "correction_ids.corrected_value")
    def _compute_effective(self):
        for reading in self:
            correction = reading.correction_ids.filtered(
                lambda item: item.state == "approved"
            )
            reading.effective_value = (
                correction.corrected_value if correction else reading.value
            )

    _date_unique = models.Constraint(
        "UNIQUE(meter_id, date)", "A meter reading already exists at that instant."
    )
    _nonnegative = models.Constraint(
        "CHECK(value >= 0)", "Meter readings cannot be negative."
    )

    @api.model_create_multi
    def create(self, vals_list):
        if any(set(vals) & {"effective_value", "correction_ids"} for vals in vals_list):
            raise AccessError(
                _("Effective readings are controlled by correction approval.")
            )
        values = []
        for incoming in vals_list:
            vals = dict(incoming)
            meter = self.env["equipment.operation.meter"].browse(vals.get("meter_id"))
            _validate_meter_equipment(vals, meter)
            vals.setdefault("company_id", meter.company_id.id)
            values.append(vals)
        records = super().create(values)
        records.meter_id.equipment_id._lock()
        records.meter_id._lock()
        for reading in records:
            if not reading.meter_id.active:
                raise ValidationError(
                    _("Readings cannot be added to an archived meter.")
                )
            before = self.search(
                [("meter_id", "=", reading.meter_id.id), ("date", "<", reading.date)],
                order="date desc, id desc",
                limit=1,
            )
            after = self.search(
                [("meter_id", "=", reading.meter_id.id), ("date", ">", reading.date)],
                order="date, id",
                limit=1,
            )
            if (before and reading.value < before.effective_value) or (
                after and reading.value > after.effective_value
            ):
                raise ValidationError(
                    _("Reading must be consistent with both neighboring readings.")
                )
        return records

    def write(self, vals):
        raise AccessError(
            _(
                "Meter readings are immutable. Document a replacement or a correction request."
            )
        )

    @api.ondelete(at_uninstall=False)
    def _unlink_except_reading(self):
        raise UserError(_("Meter readings must be retained for audit."))
