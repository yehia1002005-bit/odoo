from odoo import fields, models, _


class OperationRequest(models.Model):
    _inherit = "equipment.operation.request"

    stock_picking_id = fields.Many2one(
        "stock.picking",
        string="Handling Transfer",
        check_company=True,
        ondelete="restrict",
        index=True,
    )


class StockPicking(models.Model):
    _inherit = "stock.picking"

    equipment_operation_request_ids = fields.One2many(
        "equipment.operation.request", "stock_picking_id"
    )

    def action_equipment_operation_requests(self):
        self.ensure_one()
        self.check_access("read")
        self.env["equipment.operation.request"].check_access("read")
        action = self.env["ir.actions.actions"]._for_xml_id(
            "equipment_operations_management.action_requests"
        )
        action.update(
            {
                "name": _("Equipment Handling Requests"),
                "domain": [("stock_picking_id", "=", self.id)],
                "context": {
                    "default_stock_picking_id": self.id,
                    "default_company_id": self.company_id.id,
                    "default_customer_id": self.partner_id.id,
                },
            }
        )
        return action
