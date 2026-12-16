from odoo import api, models, _

class ReportInspection(models.AbstractModel):
    _name = "report.equipment_operations_inspection.inspection"
    _inherit = "equipment.operation.print.base"
    _description = "Equipment Inspection Report"
    _report_model = "equipment.operation.inspection"
    _report_fields = ('name', 'state', 'equipment_id', 'location_id', 'template_id', 'kind', 'inspector_id', 'reviewed_by_id', 'corrective_action', 'released_by_id', 'released_at')

    @api.model
    def _get_report_values(self, docids, data=None):
        values = super()._get_report_values(docids, data=data)
        for document in values['print_documents']:
            lines = document['record'].line_ids
            lines.check_access('read')
            lines.read(['name', 'critical', 'result', 'note'])
            metadata = lines.fields_get(['name', 'critical', 'result', 'note'])
            results = dict(metadata['result']['selection'])
            document['sections'] = [{
                'title': _('Inspection Checklist Results'),
                'headers': [metadata[key]['string'] for key in ('name', 'critical', 'result', 'note')],
                'rows': [[line.name, _('Yes') if line.critical else _('No'),
                          results.get(line.result, ''), line.note or ''] for line in lines],
            }]
        return values

class ReportDowntime(models.AbstractModel):
    _name = "report.equipment_operations_inspection.downtime"
    _inherit = "equipment.operation.print.base"
    _description = "Breakdown and Downtime Report"
    _report_model = "equipment.operation.downtime"
    _report_fields = ('name', 'state', 'equipment_id', 'location_id', 'operation_log_id', 'reason', 'start', 'repair_start', 'repair_end', 'repair_hours', 'downtime_hours', 'end', 'maintenance_id', 'corrective_action', 'approved_by_id')

