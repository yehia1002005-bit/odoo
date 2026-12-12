from odoo import models

class ReportExecutive(models.AbstractModel):
    _name = "report.equipment_operations_dashboard.executive"
    _inherit = "equipment.operation.print.base"
    _description = "Executive Equipment Performance Report"
    _report_model = "equipment.operation.dashboard"
    _report_fields = ('name', 'company_id', 'location_id', 'equipment_id', 'date_from', 'date_to', 'equipment_count', 'available_count', 'operating_count', 'maintenance_count', 'broken_count', 'rented_count', 'operating_hours', 'productive_hours', 'waiting_hours', 'downtime_hours', 'utilization', 'availability', 'mtbf_hours', 'mttr_hours')

