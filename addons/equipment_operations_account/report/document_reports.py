from odoo import models

class ReportEquipmentCost(models.AbstractModel):
    _name = "report.equipment_operations_account.equipment_cost"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Cost Statement"
    _report_model = "equipment.operation.cost"
    _report_fields = ('name', 'state', 'date', 'equipment_id', 'order_id', 'location_id', 'basis', 'kind', 'currency_id', 'estimated_amount', 'source_line_id', 'allocation_ratio', 'actual_amount')

class ReportProfitability(models.AbstractModel):
    _name = "report.equipment_operations_account.profitability"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Profitability Report"
    _report_model = "equipment.operation.dashboard"
    _report_fields = ('name', 'company_id', 'location_id', 'equipment_id', 'date_from', 'date_to', 'currency_id', 'posted_external_revenue', 'allocated_posted_cost', 'allocated_result', 'contribution', 'gross_profit', 'cost_per_operating_hour', 'allocated_margin', 'roi_percent', 'annualized_cash_payback_years', 'break_even_revenue')

