from odoo import fields, models, _


class OperatingLog(models.Model):
    _inherit = "equipment.operation.log"

    def action_record_energy(self):
        self.ensure_one()
        self.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Measured Fuel / Energy"),
            "res_model": "equipment.operation.fuel.log",
            "view_mode": "list,form",
            "domain": [("operation_log_id", "=", self.id)],
            "context": {
                "default_operation_log_id": self.id,
                "default_location_id": self.location_id.id,
                "default_company_id": self.company_id.id,
            },
        }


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

    equipment_maintenance_request_id = fields.Many2one(
        "maintenance.request",
        check_company=True,
        ondelete="restrict",
        string="Equipment Maintenance Job",
    )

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


class MaintenanceRequest(models.Model):
    _inherit = "maintenance.request"

    equipment_spare_picking_ids = fields.One2many(
        "stock.picking",
        "equipment_maintenance_request_id",
        string="Spare Part Transfers",
    )

    def action_open_equipment_spares(self):
        self.ensure_one()
        self.check_access("read")
        self.env["stock.picking"].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Maintenance Spare Transfers"),
            "res_model": "stock.picking",
            "view_mode": "list,form",
            "domain": [("equipment_maintenance_request_id", "=", self.id)],
            "context": {
                "default_equipment_maintenance_request_id": self.id,
                "default_company_id": self.company_id.id,
            },
        }
