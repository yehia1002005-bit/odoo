from odoo import api, models
from odoo.tools.misc import formatLang, format_date, format_datetime


class EquipmentPrintBase(models.AbstractModel):
    _name = "equipment.operation.print.base"
    _description = "Access-controlled equipment document printing"
    _report_model = None
    _report_fields = ()
    _undefined_flags = {
        "productivity": "productivity_defined", "variance_percent": "variance_defined", "rate": "rate_defined",
        "utilization": "utilization_defined", "availability": "availability_defined",
        "cost_per_operating_hour": "cost_per_hour_defined", "allocated_margin": "margin_defined",
        "roi_percent": "roi_defined", "annualized_cash_payback_years": "payback_defined",
        "break_even_revenue": "break_even_defined", "mtbf_hours": "mtbf_defined",
        "mttr_hours": "mttr_defined",
    }

    @api.model
    def _get_report_values(self, docids, data=None):
        records = self.env[self._report_model].browse(docids).exists()
        records.check_access("read")
        names = list(self._report_fields)
        flags = [self._undefined_flags[name] for name in names if name in self._undefined_flags]
        meter_columns = self._report_model == 'equipment.operation.log' and any(
            name in names for name in ('start_value', 'end_value'))
        if meter_columns:
            flags += ['meter_id', 'actual_start', 'actual_end']
        # Explicit read enforces field-group restrictions as well as record rules.
        records.read(list(dict.fromkeys(names + flags)))
        metadata = records.fields_get(names)
        documents = []
        for record in records:
            cells = []
            for name in names:
                field = record._fields[name]
                value = record[name]
                flag = self._undefined_flags.get(name)
                missing_meter = (meter_columns and name in ('start_value', 'end_value') and
                    (not record.meter_id or not record['actual_start' if name == 'start_value' else 'actual_end']))
                if missing_meter or (flag and not record[flag]) or (self._report_model == "equipment.operation.dashboard"
                    and record.activity_scope_filtered and (field.type == "monetary" or name in self._undefined_flags)) :
                    text = "—"
                elif field.type in ("many2one", "one2many", "many2many"):
                    text = ", ".join(value.mapped("display_name"))
                elif field.type == "selection":
                    text = dict(metadata[name].get("selection", [])).get(value, "")
                elif field.type == "datetime":
                    text = format_datetime(self.env, value) if value else ""
                elif field.type == "date":
                    text = format_date(self.env, value) if value else ""
                elif field.type == "monetary":
                    text = formatLang(self.env, value, currency_obj=record[field.get_currency_field(record)])
                elif field.type in ("float", "integer"):
                    precision = field.get_digits(self.env) if field.type == "float" else None
                    text = formatLang(self.env, value, digits=0 if field.type == "integer" else precision[1] if precision else 2)
                else:
                    text = str(value) if value is not False else ""
                cells.append((metadata[name]["string"], text))
            documents.append({"record": record, "cells": cells})
        return {"doc_ids": records.ids, "doc_model": self._report_model, "docs": records,
                "print_documents": documents,
                "report_title": self.env['ir.actions.report'].search([
                    ('report_name', '=', self._name.removeprefix('report.'))], limit=1).name}
