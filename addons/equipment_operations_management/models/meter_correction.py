from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .meter import _validate_meter_equipment


class MeterCorrection(models.Model):
    _name = "equipment.operation.meter.correction"
    _inherit = "equipment.operation.document"
    _description = "Approved Meter Reading Correction"

    reading_id = fields.Many2one(
        "equipment.operation.meter.reading",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    meter_id = fields.Many2one(related="reading_id.meter_id", store=True)
    equipment_id = fields.Many2one(related="reading_id.equipment_id", store=True, index=True, string="Equipment")
    corrected_value = fields.Float(required=True, digits=(16, 3))
    reason = fields.Text(required=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    approver_id = fields.Many2one("res.users", readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    approval_key = fields.Char(compute="_compute_key", store=True)
    _key_unique = models.Constraint(
        "UNIQUE(approval_key)",
        "An approved correction already exists for this reading.",
    )
    _nonnegative = models.Constraint(
        "CHECK(corrected_value >= 0)", "Corrected values cannot be negative."
    )

    @api.depends("state", "reading_id")
    def _compute_key(self):
        for correction in self:
            correction.approval_key = (
                str(correction.reading_id.id)
                if correction.state == "approved"
                else False
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        if any(
            set(vals) & {"approver_id", "approved_at", "approval_key"}
            for vals in vals_list
        ):
            raise AccessError(_("Correction approval evidence is protected."))
        values = []
        for vals in vals_list:
            vals = dict(vals)
            reading = self.env["equipment.operation.meter.reading"].browse(
                vals.get("reading_id")
            )
            reading.check_access("read")
            _validate_meter_equipment(vals, reading.meter_id)
            if "meter_id" in vals and vals["meter_id"] != reading.meter_id.id:
                raise ValidationError(_("The correction meter must match the original reading."))
            vals.pop("meter_id", None)
            vals.update(
                company_id=reading.company_id.id, location_id=reading.location_id.id
            )
            values.append(vals)
        return super()._prepare_create_values(values)

    def write(self, vals):
        if set(vals) & {"reading_id", "meter_id", "equipment_id", "approver_id", "approved_at", "approval_key"}:
            raise AccessError(
                _("Correction source and approval evidence are protected.")
            )
        return super().write(vals)

    def action_submit(self):
        return self._transition("submitted", {"draft"}, "group_manager")

    def action_reject(self):
        return self._transition("rejected", {"submitted"}, "group_manager")

    def action_approve(self):
        self._require_group("group_manager")
        self._lock()
        self.meter_id.equipment_id._lock()
        self.meter_id._lock()
        for correction in self:
            if (
                correction.state != "submitted"
                or correction.create_uid == self.env.user
            ):
                raise UserError(
                    _(
                        "A submitted meter correction requires independent manager approval."
                    )
                )
            reading = correction.reading_id
            if reading.correction_ids.filtered(lambda item: item.state == "approved"):
                raise UserError(
                    _("An approved correction already exists for this reading.")
                )
            neighbors = self.env["equipment.operation.meter.reading"].search(
                [("meter_id", "=", reading.meter_id.id), ("id", "!=", reading.id)],
                order="date, id",
            )
            before = neighbors.filtered(lambda item: item.date < reading.date)[-1:]
            after = neighbors.filtered(lambda item: item.date > reading.date)[:1]
            if (before and correction.corrected_value < before.effective_value) or (
                after and correction.corrected_value > after.effective_value
            ):
                raise ValidationError(
                    _(
                        "The corrected value must remain between neighboring effective readings."
                    )
                )
            correction._workflow_write(
                {
                    "state": "approved",
                    "approver_id": self.env.uid,
                    "approved_at": fields.Datetime.now(),
                }
            )
            reading.meter_id.invalidate_recordset(["current_value"])
        return True
