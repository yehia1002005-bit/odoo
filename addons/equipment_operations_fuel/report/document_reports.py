from odoo import models

class ReportFuelIssue(models.AbstractModel):
    _name = "report.equipment_operations_fuel.fuel_issue"
    _inherit = "equipment.operation.print.base"
    _description = "Fuel Issue Voucher"
    _report_model = "equipment.operation.fuel.request"
    _report_fields = ('name', 'state', 'order_id', 'equipment_id', 'product_id', 'quantity', 'uom_id', 'issued_quantity', 'returned_quantity', 'net_issued_quantity', 'picking_id', 'requester_id', 'approver_id')

class ReportFuelConsumption(models.AbstractModel):
    _name = "report.equipment_operations_fuel.fuel_consumption"
    _inherit = "equipment.operation.print.base"
    _description = "Fuel and Energy Consumption Report"
    _report_model = "equipment.operation.fuel.log"
    _report_fields = ('name', 'state', 'operation_log_id', 'equipment_id', 'product_id', 'energy_kind', 'measured_at', 'measured_quantity', 'uom_id', 'rate', 'variance_percent', 'evidence_reference')

