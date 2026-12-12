from odoo import models


class EquipmentLinks(models.Model):
    _inherit = "maintenance.equipment"

    def _operation_record_links(self):
        return {
            **super()._operation_record_links(),
            "equipment.operation.fuel.log": "equipment_id",
        }

    def action_open_fuel(self):
        return self._open_operation_records("equipment.operation.fuel.log")
