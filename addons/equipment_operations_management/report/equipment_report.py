from odoo import api, models, _
from odoo.exceptions import UserError


class EquipmentIdentityReport(models.AbstractModel):
    _name = "report.equipment_operations_management.equipment_identity"
    _description = "Equipment Identity and QR Report"

    @api.model
    def _get_report_values(self, docids, data=None):
        equipment = self.env["maintenance.equipment"].browse(docids).exists()
        equipment.check_access("read")
        if any(not asset.operation_enabled for asset in equipment):
            raise UserError(
                _("Equipment labels are available for managed equipment only.")
            )
        return {
            "doc_ids": equipment.ids,
            "doc_model": "maintenance.equipment",
            "docs": equipment,
        }


class WorkOrderReport(models.AbstractModel):
    _name = "report.equipment_operations_management.work_order_summary"
    _description = "Equipment Work Order Execution Report"

    @api.model
    def _get_report_values(self, docids, data=None):
        orders = self.env["equipment.operation.order"].browse(docids).exists()
        orders.check_access("read")
        return {
            "doc_ids": orders.ids,
            "doc_model": "equipment.operation.order",
            "docs": orders,
        }
