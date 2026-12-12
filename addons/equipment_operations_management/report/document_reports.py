from odoo import models

class ReportOperationRequest(models.AbstractModel):
    _name = "report.equipment_operations_management.operation_request"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Operation Request"
    _report_model = "equipment.operation.request"
    _report_fields = ('name', 'state', 'request_date', 'requester_id', 'location_id', 'operation_type_id', 'category_id', 'requested_equipment_count', 'planned_start', 'planned_end', 'target_quantity', 'uom_id', 'customer_id', 'purpose', 'approver_id', 'approved_at')

class ReportDailyLog(models.AbstractModel):
    _name = "report.equipment_operations_management.daily_log"
    _inherit = "equipment.operation.print.base"
    _description = "Daily Equipment Operation Log"
    _report_model = "equipment.operation.log"
    _report_fields = ('name', 'state', 'date', 'order_id', 'equipment_id', 'operator_id', 'location_id', 'actual_start', 'actual_end', 'start_value', 'end_value', 'productive_hours', 'waiting_hours', 'downtime_hours', 'completed_quantity', 'uom_id', 'trips', 'approved_by_id', 'approved_at')

class ReportProductivity(models.AbstractModel):
    _name = "report.equipment_operations_management.productivity"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Productivity Report"
    _report_model = "equipment.operation.log"
    _report_fields = ('name', 'state', 'date', 'order_id', 'equipment_id', 'operator_id', 'category_id', 'productive_hours', 'completed_quantity', 'uom_id', 'productivity')

class ReportTransfer(models.AbstractModel):
    _name = "report.equipment_operations_management.transfer"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Transfer Report"
    _report_model = "equipment.operation.transfer"
    _report_fields = ('name', 'state', 'equipment_id', 'location_id', 'destination_id', 'planned_date', 'dispatched_by_id', 'dispatched_at', 'received_by_id', 'received_at', 'note')

