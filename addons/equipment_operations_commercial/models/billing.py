from odoo import api, fields, models, Command, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare


class BillingWizard(models.TransientModel):
    _name = "equipment.operation.billing.wizard"
    _description = "Equipment Partial Billing and Quotation Recovery"

    log_id = fields.Many2one("equipment.operation.log", required=True)
    quantity = fields.Float(string="Quantity to Invoice", digits="Product Unit")
    uom_id = fields.Many2one(related="log_id.service_product_id.uom_id")
    reason = fields.Text()
    invoice_id = fields.Many2one("account.move", readonly=True, copy=False)

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(vals.get("invoice_id") for vals in values):
            raise AccessError(_("Invoice evidence is action-controlled."))
        return values

    def write(self, vals):
        if "invoice_id" in vals:
            raise AccessError(_("Invoice evidence is action-controlled."))
        if any(wizard.invoice_id for wizard in self) and set(vals) & {
            "log_id",
            "quantity",
        }:
            raise UserError(
                _("Create a new billing request to change an invoiced quantity.")
            )
        return super().write(vals)

    def action_invoice(self):
        self.ensure_one()
        log = self.log_id
        log._require_commercial()
        log.order_id._lock()
        log._lock()
        self.invalidate_recordset()
        if self.invoice_id:
            return {
                "type": "ir.actions.act_window",
                "res_model": "account.move",
                "res_id": self.invoice_id.id,
                "view_mode": "form",
            }
        line = log.sale_line_ids
        if len(line) != 1 or line.order_id.state != "sale":
            raise UserError(
                _("Confirm the source service sale before partial invoicing.")
            )
        allowed = log._billable_quantity(line.product_id, line.equipment_billing_basis)
        remaining = min(line.qty_to_invoice, allowed - line.qty_invoiced)
        if (
            self.quantity <= 0
            or float_compare(
                self.quantity,
                remaining,
                precision_digits=self.env["decimal.precision"].precision_get(
                    "Product Unit"
                ),
            )
            > 0
        ):
            raise ValidationError(
                _(
                    "Invoice a positive quantity within the remaining approved service quantity."
                )
            )
        values = line.order_id._prepare_invoice()
        values["invoice_line_ids"] = [
            Command.create(line._prepare_invoice_line(quantity=self.quantity))
        ]
        invoice = self.env["account.move"].with_company(log.company_id).create(values)
        invoice.message_post(
            body=_("Partial equipment service invoice from %s", log.name)
        )
        super(BillingWizard, self).write({"invoice_id": invoice.id})
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": invoice.id,
            "view_mode": "form",
        }

    def action_restore_sale(self):
        self.ensure_one()
        log = self.log_id
        log._require_commercial()
        log.order_id._lock()
        log._lock()
        sale = log.sale_line_ids.order_id
        if not self.reason or not self.reason.strip():
            raise ValidationError(
                _("Document a reason before restoring a cancelled service quotation.")
            )
        if len(sale) != 1 or sale.state != "cancel" or log.state != "approved":
            raise UserError(
                _("Select an approved service log with a cancelled quotation.")
            )
        if sale.invoice_ids.filtered(lambda move: move.state != "cancel"):
            raise UserError(
                _(
                    "Cancel draft invoices or use native credit procedures before quotation recovery."
                )
            )
        sale.action_draft()
        sale.message_post(
            body=_(
                "Equipment quotation restored with retained source allocations. Reason: %s",
                self.reason,
            )
        )
        return {
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "res_id": sale.id,
            "view_mode": "form",
        }


class OperationLog(models.Model):
    _inherit = "equipment.operation.log"

    def action_open_billing(self):
        self.ensure_one()
        self._require_commercial()
        return {
            "type": "ir.actions.act_window",
            "name": _("Partial Billing / Quotation Recovery"),
            "res_model": "equipment.operation.billing.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_log_id": self.id},
        }
