from odoo import models


class OrderReadiness(models.Model):
    _inherit = "equipment.operation.order"

    def _filter_dispatch_candidates(self, candidates):
        candidates = super()._filter_dispatch_candidates(candidates)
        plans = (
            self.env["equipment.operation.maintenance.plan"]
            .sudo()
            .search(
                [
                    ("equipment_id", "in", candidates.ids),
                    ("active", "=", True),
                    ("block_when_due", "=", True),
                ]
            )
        )
        due = plans.filtered(
            lambda plan: plan.meter_id.current_value >= plan.next_due_value
        ).equipment_id
        return candidates.filtered(
            lambda equipment: (
                equipment not in due
                and not equipment._has_critical_defect()
                and equipment._certificates_cover(self.planned_start, self.planned_end)
            )
        )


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
