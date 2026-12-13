from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .commercial import BILLING_BASES
from odoo.addons.equipment_operations_management.models.common import _lock_revision


class EquipmentPricingCompany(models.Model):
    _inherit = "res.company"

    equipment_rate_revision = fields.Integer(default=0, readonly=True, copy=False,
                                              groups="base.group_system")


class OperationRate(models.Model):
    _name = "equipment.operation.rate"
    _inherit = ["equipment.operation.mixin", "mail.thread"]
    _description = "Equipment Service Price Rule"
    _order = "sequence, id"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    sequence = fields.Integer(default=10)
    category_id = fields.Many2one("maintenance.equipment.category", check_company=True)
    customer_id = fields.Many2one("res.partner", check_company=True)
    location_id = fields.Many2one("equipment.operation.location", check_company=True)
    operation_type_id = fields.Many2one("equipment.operation.type", check_company=True)
    valid_from = fields.Date(required=True)
    valid_until = fields.Date(required=True)
    product_id = fields.Many2one("product.product", required=True, check_company=True)
    basis = fields.Selection(BILLING_BASES, required=True, default="operating")
    period_hours = fields.Float(
        default=8,
        required=True,
        help="Approved operating hours per contractual shift/day/week/month. This is a contract unit, not a calendar-month calculation.",
    )
    round_up = fields.Boolean(string="Round Contract Periods Up")
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id
    )
    price_unit = fields.Monetary(required=True, tracking=True)
    _period = models.Constraint(
        "CHECK(valid_until >= valid_from AND period_hours > 0 AND price_unit >= 0)",
        "Rate dates, period hours and price must be valid.",
    )

    def _lock_company_scope(self, companies):
        _lock_revision(companies, "equipment_rate_revision")

    @api.constrains("active", "company_id", "sequence", "category_id", "customer_id",
                    "location_id", "operation_type_id", "valid_from", "valid_until")
    def _check_unique_rate_scope(self):
        # Scope includes optional dimensions with NULL treated as the generic
        # dimension. Serialize the company even when this is its first rate.
        self._lock_company_scope(self.company_id)
        for rate in self.filtered("active"):
            domain = [("id", "!=", rate.id), ("company_id", "=", rate.company_id.id),
                      ("active", "=", True), ("sequence", "=", rate.sequence),
                      ("valid_from", "<=", rate.valid_until),
                      ("valid_until", ">=", rate.valid_from)]
            domain += [(dimension, "=", rate[dimension].id or False) for dimension in
                       ("category_id", "customer_id", "location_id", "operation_type_id")]
            # Existence only: hidden pricing records must not allow duplicates.
            if self.sudo().search_count(domain, limit=1):
                raise ValidationError(_(
                    "An active service rate already covers this scope and priority during the selected dates. "
                    "Change the effective period or use an explicit different priority."))

    @api.constrains("product_id")
    def _check_product(self):
        if any(
            rate.product_id.type != "service"
            or rate.product_id.invoice_policy != "order"
            for rate in self
        ):
            raise ValidationError(
                _("Use ordered-quantity invoiced service products for equipment rates.")
            )

    def _check_log(self, log):
        self.ensure_one()
        if (
            self.company_id != log.company_id
            or not self.valid_from <= log.date <= self.valid_until
            or (self.category_id and self.category_id != log.equipment_id.category_id)
            or (
                self.customer_id
                and self.customer_id != log.order_id.request_id.customer_id
            )
            or (self.location_id and self.location_id != log.location_id)
            or (
                self.operation_type_id
                and self.operation_type_id != log.order_id.operation_type_id
            )
        ):
            raise ValidationError(
                _(
                    "The service rate does not match the approved log's company, customer, site, category or date."
                )
            )


class RentalAgreement(models.Model):
    _name = "equipment.operation.rental"
    _inherit = "equipment.operation.document"
    _description = "Equipment Rental In Contract"

    supplier_id = fields.Many2one("res.partner", required=True, check_company=True)
    equipment_id = fields.Many2one(
        "maintenance.equipment", required=True, check_company=True, ondelete="restrict"
    )
    product_id = fields.Many2one("product.product", required=True, check_company=True)
    start = fields.Datetime(required=True)
    end = fields.Datetime(required=True)
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id
    )
    base_amount = fields.Monetary(required=True)
    included_hours = fields.Float(required=True)
    overtime_rate = fields.Monetary()
    waiting_rate = fields.Monetary()
    operator_amount = fields.Monetary()
    fuel_responsibility = fields.Selection(
        [("supplier", "Supplier"), ("company", "Company")],
        default="company",
        required=True,
    )
    maintenance_responsibility = fields.Selection(
        [("supplier", "Supplier"), ("company", "Company")],
        default="supplier",
        required=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Approved Contract"),
            ("settled", "Settlement Prepared"),
        ],
        default="draft",
        required=True,
        readonly=True,
        tracking=True,
    )
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    purchase_id = fields.Many2one(
        "purchase.order", check_company=True, readonly=True, copy=False
    )
    operating_hours = fields.Float(readonly=True, copy=False)
    waiting_hours = fields.Float(readonly=True, copy=False)
    extra_hours = fields.Float(readonly=True, copy=False)
    settlement_amount = fields.Monetary(readonly=True, copy=False)
    source_log_ids = fields.Many2many(
        "equipment.operation.log",
        "equipment_rental_source_log_rel",
        readonly=True,
        copy=False,
    )
    _period = models.Constraint(
        'CHECK("end" > start)', "Rental end must follow its start."
    )
    _positive = models.Constraint(
        "CHECK(base_amount >= 0 AND included_hours >= 0 AND overtime_rate >= 0 AND waiting_rate >= 0 AND operator_amount >= 0)",
        "Rental quantities and charges cannot be negative.",
    )

    def _require_commercial(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_commercial.group_commercial"
        ):
            raise AccessError(
                _("Only equipment commercial officers may manage rental settlements.")
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(
            set(vals)
            & {
                "approved_by_id",
                "purchase_id",
                "operating_hours",
                "waiting_hours",
                "extra_hours",
                "settlement_amount",
                "source_log_ids",
            }
            for vals in values
        ):
            raise AccessError(_("Rental settlement evidence is action-controlled."))
        return values

    def write(self, vals):
        if set(vals) & {
            "approved_by_id",
            "purchase_id",
            "operating_hours",
            "waiting_hours",
            "extra_hours",
            "settlement_amount",
            "source_log_ids",
        }:
            raise AccessError(_("Rental settlement evidence is action-controlled."))
        return super().write(vals)

    @api.constrains("equipment_id", "location_id", "product_id")
    def _check_equipment(self):
        for rental in self:
            if (
                rental.equipment_id.ownership != "rented"
                or rental.equipment_id.operation_location_id != rental.location_id
                or rental.product_id.type != "service"
            ):
                raise ValidationError(
                    _("Use rented equipment at this site and a rental service product.")
                )

    def action_approve(self):
        self._require_commercial()
        self._lock()
        self.equipment_id._lock()
        for rental in self:
            if rental.state != "draft" or rental.create_uid == self.env.user:
                raise UserError(
                    _("Rental contracts require independent commercial approval.")
                )
            if self.sudo().search_count(
                [
                    ("equipment_id", "=", rental.equipment_id.id),
                    ("state", "in", ["active", "settled"]),
                    ("start", "<", rental.end),
                    ("end", ">", rental.start),
                ],
                limit=1,
            ):
                raise ValidationError(
                    _(
                        "An approved rental contract already covers this equipment period."
                    )
                )
            rental._workflow_write({"state": "active", "approved_by_id": self.env.uid})
        return True

    def action_prepare_settlement(self):
        self.ensure_one()
        self._require_commercial()
        self._lock()
        self.equipment_id._lock()
        if not self.purchase_id:
            if self.state != "active" or fields.Datetime.now() < self.end:
                raise UserError(
                    _("Settle an approved rental after the contract period has ended.")
                )
            logs = self.env["equipment.operation.log"].search(
                [
                    ("equipment_id", "=", self.equipment_id.id),
                    ("actual_start", "<", self.end),
                    "|",
                    ("actual_end", ">", self.start),
                    ("actual_end", "=", False),
                ]
            )
            if any(log.state != "approved" for log in logs):
                raise UserError(_("Approve all rental-period logs before settlement."))
            hours = waiting = 0
            for segment in logs.segment_ids:
                if not segment.end:
                    raise UserError(
                        _("Close all operating segments before rental settlement.")
                    )
                clipped = max(
                    0,
                    (
                        min(segment.end, self.end) - max(segment.start, self.start)
                    ).total_seconds()
                    / 3600,
                )
                if segment.kind in ("productive", "nonproductive"):
                    hours += clipped
                elif segment.kind == "waiting":
                    waiting += clipped
            extra = max(0, hours - self.included_hours)
            amount = self.currency_id.round(
                self.base_amount
                + extra * self.overtime_rate
                + waiting * self.waiting_rate
                + self.operator_amount
            )
            purchase = self.env["purchase.order"].create(
                {
                    "partner_id": self.supplier_id.id,
                    "company_id": self.company_id.id,
                    "currency_id": self.currency_id.id,
                    "origin": self.name,
                    "order_line": [
                        fields.Command.create(
                            {
                                "product_id": self.product_id.id,
                                "name": self.name,
                                "product_qty": 1,
                                "product_uom_id": self.product_id.uom_id.id,
                                "price_unit": amount,
                                "equipment_operation_equipment_id": self.equipment_id.id,
                                "equipment_rental_start": self.start,
                                "equipment_rental_end": self.end,
                                "equipment_minimum_hours": self.included_hours,
                                "equipment_fuel_responsibility": self.fuel_responsibility,
                                "equipment_maintenance_responsibility": self.maintenance_responsibility,
                            }
                        )
                    ],
                }
            )
            self._workflow_write(
                {
                    "state": "settled",
                    "purchase_id": purchase.id,
                    "operating_hours": hours,
                    "waiting_hours": waiting,
                    "extra_hours": extra,
                    "settlement_amount": amount,
                    "source_log_ids": [fields.Command.set(logs.ids)],
                }
            )
        return {
            "type": "ir.actions.act_window",
            "res_model": "purchase.order",
            "res_id": self.purchase_id.id,
            "view_mode": "form",
        }
