from odoo import models

class ReportInspection(models.AbstractModel):
    _name = "report.equipment_operations_inspection.inspection"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Inspection Report"
    _report_model = "equipment.operation.inspection"
    _report_fields = ('name', 'state', 'equipment_id', 'location_id', 'template_id', 'kind', 'inspector_id', 'reviewed_by_id', 'corrective_action', 'released_by_id', 'released_at')

class ReportDowntime(models.AbstractModel):
    _name = "report.equipment_operations_inspection.downtime"
    _inherit = "equipment.operation.print.base"
    _description = "Breakdown and Downtime Report"
    _report_model = "equipment.operation.downtime"
    _report_fields = ('name', 'state', 'equipment_id', 'location_id', 'operation_log_id', 'reason', 'start', 'repair_start', 'repair_end', 'repair_hours', 'downtime_hours', 'end', 'maintenance_id', 'corrective_action', 'approved_by_id')

