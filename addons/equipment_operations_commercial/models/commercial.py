from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare
from math import ceil


BILLING_BASES = [
    ("calendar_day", "Calendar Days (elapsed hire)"),
    ("calendar_week", "Calendar Weeks (elapsed hire)"),
    ("calendar_month", "Calendar Months (elapsed hire)"),
    ("operating", "Operating Hours"),
    ("productive", "Productive Hours"),
    ("quantity", "Approved Output Quantity"),
    ("fixed", "Fixed Operation"),
    ("trip", "Trips"),
    ("shift", "Contract Shifts"),
    ("day", "Contract Days"),
    ("week", "Contract Weeks"),
    ("month", "Contract Months"),
    ("waiting", "Waiting Hours"),
]


class OperationLog(models.Model):
    _inherit = "equipment.operation.log"

    service_product_id = fields.Many2one(
        "product.product",
        check_company=True,
        groups="equipment_operations_commercial.group_commercial",
    )
    billing_basis = fields.Selection(
        BILLING_BASES,
        default="operating",
        required=True,
        groups="equipment_operations_commercial.group_commercial",
    )
    sale_line_ids = fields.One2many(
        "sale.order.line",
        "equipment_operation_log_id",
        readonly=True,
        groups="equipment_operations_commercial.group_commercial",
    )
    rate_id = fields.Many2one(
        "equipment.operation.rate",
        check_company=True,
        groups="equipment_operations_commercial.group_commercial",
    )
    billing_period_hours = fields.Float(
        default=8, groups="equipment_operations_commercial.group_commercial"
    )
    billing_round_up = fields.Boolean(
        groups="equipment_operations_commercial.group_commercial"
    )
    applied_rate_price = fields.Float(
        digits="Product Price",
        readonly=True,
        copy=False,
        groups="equipment_operations_commercial.group_commercial",
    )
    applied_rate_currency_id = fields.Many2one(
        "res.currency",
        readonly=True,
        copy=False,
        groups="equipment_operations_commercial.group_commercial",
    )
    rate_applied_at = fields.Datetime(
        readonly=True,
        copy=False,
        groups="equipment_operations_commercial.group_commercial",
    )
    _billing_period = models.Constraint(
        "CHECK(billing_period_hours > 0)", "Contract period hours must be positive."
    )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(
            set(vals)
            & {"applied_rate_price", "applied_rate_currency_id", "rate_applied_at"}
            for vals in values
        ):
            raise AccessError(
                _("Applied rate snapshots are populated only by the rate action.")
            )
        return values

    def write(self, vals):
        if set(vals) & {
            "applied_rate_price",
            "applied_rate_currency_id",
            "rate_applied_at",
        }:
            raise AccessError(
                _("Applied rate snapshots are populated only by the rate action.")
            )
        if set(vals) <= {
            "service_product_id",
            "billing_basis",
            "rate_id",
            "billing_period_hours",
            "billing_round_up",
        }:
            self._require_commercial()
            if any(log.sale_line_ids for log in self):
                raise UserError(
                    _("Commercial source data is frozen after quotation creation.")
                )
            return self._workflow_write(vals)
        return super().write(vals)

    def _require_commercial(self):
        self.check_access("write")
        if not self.env.su and not self.env.user.has_group(
            "equipment_operations_commercial.group_commercial"
        ):
            raise AccessError(
                _("Only equipment commercial officers can prepare billable services.")
            )

    def _billable_quantity(self, product, basis):
        self.ensure_one()
        if (
            self.state != "approved"
            or product.type != "service"
            or product.invoice_policy != "order"
        ):
            raise ValidationError(
                _(
                    "Use an approved log and an ordered-quantity invoiced service product."
                )
            )
        expected_uom = (
            self.uom_id
            if basis == "quantity"
            else self.env.ref("uom.product_uom_hour")
            if basis in ("operating", "productive", "waiting")
            else product.uom_id
        )
        if product.uom_id != expected_uom:
            raise ValidationError(
                _("Service unit must match the approved billing basis.")
            )
        qty = {
            "operating": self.operating_hours,
            "productive": self.productive_hours,
            "quantity": self.completed_quantity,
            "fixed": 1.0,
            "trip": self.trips,
            "waiting": self.waiting_hours,
        }.get(basis, 0)
        if basis in ("shift", "day", "week", "month"):
            qty = self.operating_hours / self.billing_period_hours
            if self.billing_round_up:
                qty = ceil(qty)
        if qty <= 0:
            raise ValidationError(_("Approved billable quantity must be positive."))
        return qty

    def action_prepare_sale(self):
        self.ensure_one()
        self._require_commercial()
        self.order_id._lock()
        self._lock()
        if self.sale_line_ids:
            sale = self.sale_line_ids.order_id
        else:
            if not self.order_id.request_id.customer_id:
                raise UserError(
                    _(
                        "External services require a customer. Internal work is not external revenue."
                    )
                )
            if (
                self.order_id.request_id.customer_id.commercial_partner_id
                == self.company_id.partner_id.commercial_partner_id
            ):
                raise UserError(
                    _(
                        "Internal operations for the same company cannot create external service sales."
                    )
                )
            if not self.service_product_id:
                self.action_apply_rate()
            if not self.service_product_id:
                raise UserError(_("Select the service product and billing basis."))
            quantity = self._billable_quantity(
                self.service_product_id, self.billing_basis
            )
            if self.billing_basis == "fixed" and self.env[
                "sale.order.line"
            ].sudo().search_count(
                [
                    ("equipment_operation_log_id.order_id", "=", self.order_id.id),
                    ("equipment_billing_basis", "=", "fixed"),
                ],
                limit=1,
            ):
                raise UserError(
                    _("A fixed work-order service has already been allocated.")
                )
            self.order_id._lock()
            sale = self.env["sale.order"].search(
                [("equipment_operation_order_id", "=", self.order_id.id)], limit=1
            )
            if not sale:
                sale = self.env["sale.order"].create(
                    {
                        "partner_id": self.order_id.request_id.customer_id.id,
                        "company_id": self.company_id.id,
                        "equipment_operation_order_id": self.order_id.id,
                        "origin": self.order_id.name,
                    }
                )
            if sale.state not in ("draft", "sent", "sale"):
                raise UserError(
                    _(
                        "The service sale is cancelled. Review its native cancellation before rebilling."
                    )
                )
            vals = {
                "order_id": sale.id,
                "product_id": self.service_product_id.id,
                "product_uom_qty": quantity,
                "product_uom_id": self.service_product_id.uom_id.id,
                "equipment_operation_log_id": self.id,
                "equipment_billing_basis": self.billing_basis,
            }
            if self.rate_id:
                self.rate_id._check_log(self)
                if not self.rate_applied_at:
                    raise UserError(
                        _("Apply the selected rate before preparing its service sale.")
                    )
                vals["price_unit"] = self.applied_rate_currency_id._convert(
                    self.applied_rate_price,
                    sale.currency_id,
                    sale.company_id,
                    self.date,
                )
            self.env["sale.order.line"].create(vals)
        return {
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "res_id": sale.id,
            "view_mode": "form",
        }

    def action_apply_rate(self):
        self.ensure_one()
        self._require_commercial()
        if self.sale_line_ids:
            raise UserError(
                _("Commercial source data is frozen after quotation creation.")
            )
        self.env["equipment.operation.rate"]._lock_company_scope(self.company_id)
        rates = self.env["equipment.operation.rate"].search(
            [
                ("company_id", "=", self.company_id.id),
                ("active", "=", True),
                ("valid_from", "<=", self.date),
                ("valid_until", ">=", self.date),
                "|",
                ("category_id", "=", False),
                ("category_id", "=", self.equipment_id.category_id.id),
                "|",
                ("customer_id", "=", False),
                ("customer_id", "=", self.order_id.request_id.customer_id.id),
                "|",
                ("location_id", "=", False),
                ("location_id", "=", self.location_id.id),
                "|",
                ("operation_type_id", "=", False),
                ("operation_type_id", "=", self.order_id.operation_type_id.id),
            ],
            order="sequence, id",
            limit=2,
        )
        if not rates:
            raise UserError(
                _(
                    "Configure a matching service rate or select a service product manually."
                )
            )
        if len(rates) > 1 and rates[0].sequence == rates[1].sequence:
            raise UserError(_(
                "Several service rates match at the same priority. Assign distinct priorities before applying a rate."))
        rates = rates[:1]
        rates._check_log(self)
        return self._workflow_write(
            {
                "rate_id": rates.id,
                "service_product_id": rates.product_id.id,
                "billing_basis": rates.basis,
                "billing_period_hours": rates.period_hours,
                "billing_round_up": rates.round_up,
                "applied_rate_price": rates.price_unit,
                "applied_rate_currency_id": rates.currency_id.id,
                "rate_applied_at": fields.Datetime.now(),
            }
        )


class SaleOrder(models.Model):
    _inherit = "sale.order"

    equipment_operation_order_id = fields.Many2one(
        "equipment.operation.order",
        check_company=True,
        ondelete="restrict",
        copy=False,
        index=True,
    )
    _equipment_order_unique = models.Constraint(
        "UNIQUE(equipment_operation_order_id)",
        "A work order already has a service quotation.",
    )


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    equipment_operation_log_id = fields.Many2one(
        "equipment.operation.log",
        check_company=True,
        ondelete="restrict",
        copy=False,
        index=True,
    )
    equipment_billing_basis = fields.Selection(
        BILLING_BASES, default="operating", required=True
    )
    _equipment_log_unique = models.Constraint(
        "UNIQUE(equipment_operation_log_id)",
        "This approved operating log has already been billed or quoted.",
    )
    equipment_fixed_order_key = fields.Char(compute="_compute_fixed_key", store=True)
    _fixed_order_unique = models.Constraint(
        "UNIQUE(equipment_fixed_order_key)",
        "A work order can have only one fixed service charge.",
    )

    @api.depends("equipment_operation_log_id", "equipment_billing_basis")
    def _compute_fixed_key(self):
        for line in self:
            line.equipment_fixed_order_key = (
                str(line.equipment_operation_log_id.order_id.id)
                if line.equipment_operation_log_id
                and line.equipment_billing_basis == "fixed"
                else False
            )

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any("equipment_fixed_order_key" in vals for vals in values):
            raise AccessError(
                _("Fixed-service allocation identity is server-controlled.")
            )
        if any(vals.get("equipment_operation_log_id") for vals in values):
            if not self.env.su and not self.env.user.has_group(
                "equipment_operations_commercial.group_commercial"
            ):
                raise AccessError(
                    _(
                        "Only equipment commercial officers can allocate approved log billing."
                    )
                )
        return values

    @api.constrains(
        "equipment_operation_log_id",
        "equipment_billing_basis",
        "product_id",
        "product_uom_qty",
        "product_uom_id",
        "order_id",
        "company_id",
    )
    def _check_equipment_billing(self):
        for line in self.filtered("equipment_operation_log_id"):
            log = line.equipment_operation_log_id
            if line.product_uom_id != line.product_id.uom_id:
                raise ValidationError(_("Service sale unit must match the approved source product unit."))
            expected = log._billable_quantity(
                line.product_id, line.equipment_billing_basis
            )
            if (
                line.order_id.equipment_operation_order_id != log.order_id
                or line.order_id.partner_id != log.order_id.request_id.customer_id
            ):
                raise ValidationError(
                    _(
                        "Service sale must match the work order and its external customer."
                    )
                )
            if float_compare(
                line.product_uom_qty,
                expected,
                precision_digits=self.env["decimal.precision"].precision_get(
                    "Product Unit"
                ),
            ):
                raise ValidationError(
                    _("Sale quantity must equal the approved log billing basis.")
                )

    def write(self, vals):
        if "equipment_fixed_order_key" in vals:
            raise AccessError(
                _("Fixed-service allocation identity is server-controlled.")
            )
        if (
            vals.get("equipment_operation_log_id")
            and not self.env.su
            and not self.env.user.has_group(
                "equipment_operations_commercial.group_commercial"
            )
        ):
            raise AccessError(
                _(
                    "Only equipment commercial officers can allocate approved log billing."
                )
            )
        if set(vals) & {
            "equipment_operation_log_id",
            "equipment_billing_basis",
            "product_id",
            "product_uom_qty",
            "product_uom_id",
            "order_id",
        } and self.filtered("equipment_operation_log_id"):
            raise UserError(
                _(
                    "Do not alter approved operating quantities. Use documented commercial correction procedures."
                )
            )
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_equipment_billing(self):
        if self.filtered("equipment_operation_log_id"):
            raise UserError(
                _(
                    "Retain operating billing allocations for audit. Cancel the quotation instead."
                )
            )

    def _prepare_invoice_line(self, **optional_values):
        vals = super()._prepare_invoice_line(**optional_values)
        if self.equipment_operation_log_id:
            vals.update(
                equipment_operation_equipment_id=self.equipment_operation_log_id.equipment_id.id,
                equipment_operation_order_id=self.equipment_operation_log_id.order_id.id,
                equipment_revenue_kind="service",
            )
        return vals


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    equipment_maintenance_request_id = fields.Many2one(
        "maintenance.request",
        check_company=True,
        ondelete="restrict",
        string="Equipment Maintenance Job",
    )

    @api.onchange("equipment_maintenance_request_id")
    def _onchange_maintenance_job(self):
        if self.equipment_maintenance_request_id:
            self.equipment_operation_equipment_id = (
                self.equipment_maintenance_request_id.equipment_id
            )

    @api.constrains(
        "equipment_maintenance_request_id", "equipment_operation_equipment_id"
    )
    def _check_maintenance_dimensions(self):
        if any(
            line.equipment_maintenance_request_id
            and line.equipment_maintenance_request_id.equipment_id
            != line.equipment_operation_equipment_id
            for line in self
        ):
            raise ValidationError(
                _(
                    "Maintenance purchase equipment must match its native maintenance job."
                )
            )

    equipment_operation_equipment_id = fields.Many2one(
        "maintenance.equipment", check_company=True, ondelete="restrict"
    )
    equipment_rental_start = fields.Datetime()
    equipment_rental_end = fields.Datetime()
    equipment_minimum_hours = fields.Float()
    equipment_fuel_responsibility = fields.Selection(
        [("supplier", "Supplier"), ("company", "Company")]
    )
    equipment_maintenance_responsibility = fields.Selection(
        [("supplier", "Supplier"), ("company", "Company")]
    )
    _equipment_rental_period = models.Constraint(
        "CHECK(equipment_rental_end IS NULL OR equipment_rental_start IS NULL OR equipment_rental_end > equipment_rental_start)",
        "Rental end must follow rental start.",
    )
    _equipment_minimum_hours = models.Constraint(
        "CHECK(equipment_minimum_hours >= 0)",
        "Minimum rental hours cannot be negative.",
    )

    def _prepare_account_move_line(self, move=False):
        vals = super()._prepare_account_move_line(move=move)
        if self.equipment_maintenance_request_id:
            vals["equipment_maintenance_request_id"] = (
                self.equipment_maintenance_request_id.id
            )
        if self.equipment_operation_equipment_id:
            vals["equipment_operation_equipment_id"] = (
                self.equipment_operation_equipment_id.id
            )
        return vals
