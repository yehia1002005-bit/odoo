from odoo import models


class EquipmentLinks(models.Model):
    _inherit = "maintenance.equipment"

    def _operation_record_links(self):
        return {
            **super()._operation_record_links(),
            "equipment.operation.inspection": "equipment_id",
            "equipment.operation.downtime": "equipment_id",
            "maintenance.request": "equipment_id",
        }

    def action_open_inspections(self):
        return self._open_operation_records("equipment.operation.inspection")

    def action_open_failures(self):
        return self._open_operation_records("equipment.operation.downtime")

    def action_open_maintenance(self):
        return self._open_operation_records("maintenance.request")
