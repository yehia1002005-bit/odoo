from odoo import models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare


class AccountMove(models.Model):
    _inherit = "account.move"

    def _post(self, soft=True):
        lines = self.filtered(
            lambda move: move.move_type in ("out_invoice", "out_refund")
        ).invoice_line_ids.filtered(
            lambda line: (
                line.equipment_revenue_kind == "service"
                or line.sale_line_ids.equipment_operation_log_id
            )
        )
        logs = lines.sale_line_ids.equipment_operation_log_id.sorted("id")
        if logs:
            logs.order_id._lock()
            logs._lock()
        for line in lines:
            source = line.sale_line_ids.filtered("equipment_operation_log_id")
            if len(source) != 1 or line.quantity <= 0:
                raise ValidationError(
                    _(
                        "Keep a positive, separate invoice line linked to each approved equipment operating log."
                    )
                )
            log = source.equipment_operation_log_id
            if (
                line.move_id.move_type == "out_invoice"
                and source.order_id.state != "sale"
            ):
                raise ValidationError(
                    _("Confirm the service sale before posting its equipment invoice.")
                )
            if (
                line.equipment_revenue_kind != "service"
                or line.equipment_operation_equipment_id != log.equipment_id
                or line.equipment_operation_order_id != log.order_id
                or line.product_id != source.product_id
                or line.move_id.partner_id.commercial_partner_id
                != log.order_id.request_id.customer_id.commercial_partner_id
            ):
                raise ValidationError(
                    _(
                        "Equipment service invoice dimensions and customer must match the approved source log."
                    )
                )
        posted = super()._post(soft=soft)
        for log in logs:
            source = log.sale_line_ids
            invoices = (
                self.env["account.move.line"]
                .sudo()
                .search(
                    [
                        ("sale_line_ids", "in", source.ids),
                        ("parent_state", "=", "posted"),
                        ("move_id.move_type", "in", ["out_invoice", "out_refund"]),
                    ]
                )
            )
            net_quantity = sum(
                line.product_uom_id._compute_quantity(
                    line.quantity, source.product_uom_id
                )
                * (-1 if line.move_id.move_type == "out_refund" else 1)
                for line in invoices
            )
            allowed = log._billable_quantity(
                source.product_id, source.equipment_billing_basis
            )
            if (
                float_compare(
                    net_quantity,
                    allowed,
                    precision_digits=self.env["decimal.precision"].precision_get(
                        "Product Unit"
                    ),
                )
                > 0
                or float_compare(
                    net_quantity,
                    0,
                    precision_digits=self.env["decimal.precision"].precision_get(
                        "Product Unit"
                    ),
                )
                < 0
            ):
                raise ValidationError(
                    _(
                        "Posted net service quantity would exceed approved operating evidence or refund more than was billed."
                    )
                )
        return posted


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def write(self, vals):
        if set(vals) & {
            "quantity",
            "product_id",
            "product_uom_id",
            "sale_line_ids",
            "equipment_operation_equipment_id",
            "equipment_operation_order_id",
            "equipment_revenue_kind",
        } and self.filtered(
            lambda line: (
                line.parent_state == "posted"
                and (
                    line.equipment_revenue_kind == "service"
                    or line.sale_line_ids.equipment_operation_log_id
                )
            )
        ):
            raise UserError(
                _(
                    "Retain posted equipment service evidence; correct it through a native credit note."
                )
            )
        return super().write(vals)
