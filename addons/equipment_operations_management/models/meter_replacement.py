from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .meter import _REPLACEMENT_TOKEN, _validate_meter_equipment


class MeterReplacement(models.Model):
    _name = "equipment.operation.meter.replacement"
    _inherit = "equipment.operation.document"
    _description = "Independently Approved Meter Replacement"

    meter_id = fields.Many2one(
        "equipment.operation.meter",
        required=True,
        check_company=True,
        ondelete="restrict",
    )
    equipment_id = fields.Many2one(related="meter_id.equipment_id", store=True)
    new_meter_name = fields.Char(required=True)
    closing_value = fields.Float(required=True, digits=(16, 3))
    initial_value = fields.Float(required=True, digits=(16, 3))
    reason = fields.Text(required=True)
    state = fields.Selection(
        [("draft", "Draft"), ("submitted", "Submitted"), ("approved", "Replaced")],
        required=True,
        default="draft",
        readonly=True,
        copy=False,
        tracking=True,
    )
    new_meter_id = fields.Many2one(
        "equipment.operation.meter", readonly=True, copy=False, ondelete="restrict"
    )
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    replaced_at = fields.Datetime(readonly=True, copy=False)
    _nonnegative = models.Constraint(
        "CHECK(closing_value >= 0 AND initial_value >= 0)",
        "Meter replacement readings cannot be negative.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if set(vals) & {"new_meter_id", "approved_by_id", "replaced_at"}:
                raise AccessError(_("Meter replacement evidence is action-controlled."))
            meter = self.env["equipment.operation.meter"].browse(vals["meter_id"])
            meter.check_access("read")
            _validate_meter_equipment(vals, meter)
            vals.update(
                company_id=meter.company_id.id, location_id=meter.location_id.id
            )
        return values

    def write(self, vals):
        if set(vals) & {"equipment_id", "meter_id", "new_meter_id", "approved_by_id", "replaced_at"}:
            raise AccessError(_("Meter replacement source and evidence are immutable."))
        return super().write(vals)

    def action_submit(self):
        return self._transition("submitted", {"draft"}, "group_manager")

    def action_return(self):
        return self._transition("draft", {"submitted"}, "group_manager")

    def action_approve(self):
        self._require_group("group_manager")
        self._lock()
        self.equipment_id._lock()
        self.meter_id._lock()
        for document in self:
            old = document.meter_id
            if document.state != "submitted" or document.create_uid == self.env.user:
                raise UserError(
                    _(
                        "A submitted meter replacement requires an independent equipment officer."
                    )
                )
            if not old.active or document.closing_value < old.current_value:
                raise ValidationError(
                    _(
                        "Use an active meter and a closing reading no lower than its effective current value."
                    )
                )
            if (
                self.env["equipment.operation.log"]
                .sudo()
                .search_count(
                    [("meter_id", "=", old.id), ("state", "in", ["running", "paused"])],
                    limit=1,
                )
            ):
                raise UserError(
                    _("Finish active logs using this meter before replacing it.")
                )
            now = fields.Datetime.now()
            Reading = self.env["equipment.operation.meter.reading"]
            same_time = Reading.search(
                [("meter_id", "=", old.id), ("date", "=", now)], limit=1
            )
            if same_time and same_time.effective_value != document.closing_value:
                raise UserError(
                    _(
                        "A different reading already exists at this instant; retry after recording its correct time."
                    )
                )
            if not same_time:
                Reading.create(
                    {
                        "meter_id": old.id,
                        "company_id": document.company_id.id,
                        "date": now,
                        "value": document.closing_value,
                        "note": document.name,
                    }
                )
            new = (
                self.env["equipment.operation.meter"]
                .with_context(_equipment_meter_replacement=_REPLACEMENT_TOKEN)
                .create(
                    {
                        "name": document.new_meter_name,
                        "equipment_id": old.equipment_id.id,
                        "company_id": old.company_id.id,
                        "kind": old.kind,
                        "uom_id": old.uom_id.id,
                        "replaces_id": old.id,
                        "replacement_reason": document.reason,
                    }
                )
            )
            Reading.create(
                {
                    "meter_id": new.id,
                    "company_id": document.company_id.id,
                    "date": now,
                    "value": document.initial_value,
                    "note": document.name,
                }
            )
            old._after_replacement(new, document)
            if old.equipment_id.primary_operation_meter_id == old:
                old.equipment_id.primary_operation_meter_id = new
            old.active = False
            document._workflow_write(
                {
                    "state": "approved",
                    "new_meter_id": new.id,
                    "approved_by_id": self.env.uid,
                    "replaced_at": now,
                }
            )
        return True
