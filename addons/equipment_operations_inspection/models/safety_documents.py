from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class CertificateType(models.Model):
    _name = "equipment.operation.certificate.type"
    _description = "Equipment Certificate Requirement"

    name = fields.Char(required=True, translate=True)
    alert_days = fields.Integer(default=30, required=True)
    _alert_days = models.Constraint(
        "CHECK(alert_days >= 0)", "Renewal alert days cannot be negative."
    )


class Category(models.Model):
    _inherit = "maintenance.equipment.category"

    required_certificate_type_ids = fields.Many2many(
        "equipment.operation.certificate.type",
        "equipment_category_certificate_type_rel",
        string="Required Operating Certificates",
    )


class Certificate(models.Model):
    _name = "equipment.operation.certificate"
    _inherit = "equipment.operation.document"
    _description = "Equipment Insurance, License and Inspection Certificate"

    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    type_id = fields.Many2one(
        "equipment.operation.certificate.type", required=True, ondelete="restrict"
    )
    reference = fields.Char(required=True)
    valid_from = fields.Date(required=True)
    valid_until = fields.Date(required=True, index=True)
    issuer_id = fields.Many2one("res.partner", check_company=True)
    state = fields.Selection(
        [("draft", "Draft"), ("valid", "Verified"), ("revoked", "Revoked")],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    verified_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    renewal_alerted = fields.Boolean(readonly=True, copy=False)
    revocation_reason = fields.Text(tracking=True)
    _period = models.Constraint(
        "CHECK(valid_until >= valid_from)",
        "Certificate expiry cannot precede its validity start.",
    )
    _reference = models.Constraint(
        "UNIQUE(equipment_id, type_id, reference)",
        "This equipment certificate reference already exists.",
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(set(vals) & {"verified_by_id", "renewal_alerted"} for vals in values):
            raise AccessError(_("Certificate verification evidence is protected."))
        return values

    @api.constrains("equipment_id", "location_id")
    def _check_site(self):
        for certificate in self:
            if (
                certificate.location_id
                != certificate.equipment_id.operation_location_id
            ):
                raise ValidationError(
                    _("Certificate site must match the equipment site.")
                )

    def write(self, vals):
        if set(vals) & {"verified_by_id", "renewal_alerted"}:
            raise AccessError(_("Certificate verification evidence is protected."))
        if set(vals) == {"revocation_reason"} and all(
            certificate.state == "valid" for certificate in self
        ):
            self._require_safety()
            return self._workflow_write(vals)
        return super().write(vals)

    def _require_safety(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_inspection.group_safety"
        ):
            raise AccessError(
                _("Certificate verification requires the safety officer role.")
            )

    def action_verify(self):
        self._require_safety()
        self._lock()
        self.equipment_id._lock()
        for certificate in self:
            if certificate.state != "draft" or certificate.create_uid == self.env.user:
                raise UserError(
                    _("A certificate requires independent safety verification.")
                )
        return self._workflow_write({"state": "valid", "verified_by_id": self.env.uid})

    def action_revoke(self):
        self._require_safety()
        self._lock()
        self.equipment_id._lock()
        if any(
            certificate.state != "valid" or not certificate.revocation_reason
            for certificate in self
        ):
            raise UserError(
                _("Document a reason before revoking a verified certificate.")
            )
        return self._workflow_write({"state": "revoked"})

    @api.model
    def _cron_renewal_alerts(self):
        today = fields.Date.today()
        for certificate in self.search(
            [("state", "=", "valid"), ("renewal_alerted", "=", False)]
        ):
            if certificate.valid_until <= today + timedelta(
                days=certificate.type_id.alert_days
            ):
                certificate.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=certificate.verified_by_id.id,
                    date_deadline=certificate.valid_until,
                    summary=_("Renew equipment certificate"),
                )
                certificate._workflow_write({"renewal_alerted": True})


class Incident(models.Model):
    _name = "equipment.operation.incident"
    _inherit = "equipment.operation.document"
    _description = "Equipment Incident and Corrective Action"

    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    description = fields.Text(required=True)
    severity = fields.Selection(
        [
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("critical", "Critical"),
        ],
        required=True,
        default="low",
    )
    kind = fields.Selection(
        [
            ("hazard", "Hazard"),
            ("near_miss", "Near Miss"),
            ("damage", "Damage"),
            ("injury", "Injury"),
        ],
        required=True,
        default="hazard",
    )
    affected_person = fields.Char(groups="equipment_operations_inspection.group_safety")
    injury_notes = fields.Text(groups="equipment_operations_inspection.group_safety")
    corrective_action = fields.Text()
    state = fields.Selection(
        [("draft", "Draft"), ("reported", "Reported"), ("closed", "Safety Reviewed")],
        required=True,
        default="draft",
        readonly=True,
        tracking=True,
    )
    reported_at = fields.Datetime(readonly=True, copy=False)
    reviewed_by_id = fields.Many2one("res.users", readonly=True, copy=False)

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(set(vals) & {"reported_at", "reviewed_by_id"} for vals in values):
            raise AccessError(_("Incident reporting and review evidence is protected."))
        return values

    @api.constrains("equipment_id", "location_id")
    def _check_site(self):
        for incident in self:
            if incident.equipment_id.operation_location_id != incident.location_id:
                raise ValidationError(_("Incident site must match the equipment site."))

    def write(self, vals):
        if set(vals) & {"reported_at", "reviewed_by_id"}:
            raise AccessError(_("Incident reporting and review evidence is protected."))
        if set(vals) <= {
            "corrective_action",
            "note",
            "affected_person",
            "injury_notes",
        } and all(incident.state == "reported" for incident in self):
            self._require_safety()
            return self._workflow_write(vals)
        return super().write(vals)

    def _require_safety(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_inspection.group_safety"
        ):
            raise AccessError(_("Only safety officers may review incidents."))

    def action_report(self):
        self._transition("reported", {"draft"}, "group_operator")
        self.equipment_id._lock()
        self._workflow_write({"reported_at": fields.Datetime.now()})
        self.filtered(
            lambda incident: incident.severity == "critical"
        ).equipment_id.sudo()._set_operation_state("inspection", source=self)
        return True

    def action_close(self):
        self._require_safety()
        self._lock()
        self.equipment_id._lock()
        for incident in self:
            if (
                incident.state != "reported"
                or not incident.corrective_action
                or incident.create_uid == self.env.user
            ):
                raise UserError(
                    _(
                        "An incident needs corrective action and independent safety review."
                    )
                )
            incident._workflow_write(
                {"state": "closed", "reviewed_by_id": self.env.uid}
            )
            if (
                incident.severity == "critical"
                and incident.equipment_id.operation_state == "inspection"
            ):
                incident.equipment_id.sudo()._set_operation_state("available", source=incident)
        return True


class Equipment(models.Model):
    _inherit = "maintenance.equipment"

    def _has_critical_defect(self):
        return super()._has_critical_defect() or bool(
            self.env["equipment.operation.incident"]
            .sudo()
            .search_count(
                [
                    ("equipment_id", "in", self.ids),
                    ("severity", "=", "critical"),
                    ("state", "=", "reported"),
                ],
                limit=1,
            )
        )

    def _certificates_cover(self, start, end):
        self.ensure_one()
        local = self.with_context(tz=self.operation_location_id.timezone)
        first = fields.Datetime.context_timestamp(local, start).date()
        last = fields.Datetime.context_timestamp(local, end).date()
        for required in self.category_id.required_certificate_type_ids:
            if (
                not self.env["equipment.operation.certificate"]
                .sudo()
                .search_count(
                    [
                        ("equipment_id", "=", self.id),
                        ("type_id", "=", required.id),
                        ("state", "=", "valid"),
                        ("valid_from", "<=", first),
                        ("valid_until", ">=", last),
                    ],
                    limit=1,
                )
            ):
                return False
        return True


class Assignment(models.Model):
    _inherit = "equipment.operation.assignment"

    def _validate_reservation(self):
        result = super()._validate_reservation()
        if any(
            not assignment.equipment_id._certificates_cover(
                assignment.planned_start, assignment.planned_end
            )
            for assignment in self
        ):
            raise ValidationError(
                _(
                    "Required verified certificates must cover the entire assignment in the operating site's timezone."
                )
            )
        return result
