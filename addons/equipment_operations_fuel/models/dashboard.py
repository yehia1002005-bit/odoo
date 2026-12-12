from odoo import api, fields, models


class FuelDashboard(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    energy_rows = fields.Json(compute="_compute_energy_rows")

    @api.depends(
        "company_id",
        "location_id",
        "equipment_id",
        "date_from",
        "date_to",
        "operator_id",
        "customer_id",
    )
    def _compute_energy_rows(self):
        for dashboard in self:
            domain = [("state", "=", "approved")]
            domain.extend(
                ("operation_log_id." + key, op, value)
                for key, op, value in dashboard._log_period_domain()
            )
            rows = []
            for product, quantity, count in self.env[
                "equipment.operation.fuel.log"
            ]._read_group(domain, ["product_id"], ["measured_quantity:sum", "__count"]):
                rows.append(
                    {
                        "key": product.id,
                        "product": product.display_name,
                        "unit": product.uom_id.display_name,
                        "quantity": quantity,
                        "measurements": count,
                    }
                )
            dashboard.energy_rows = rows

    def action_open_energy_measurements(self):
        self.ensure_one()
        self.check_access("read")
        domain = [("state", "=", "approved")]
        domain.extend(
            ("operation_log_id." + key, op, value)
            for key, op, value in self._log_period_domain()
        )
        return {
            "type": "ir.actions.act_window",
            "name": "Measured Energy Consumption",
            "res_model": "equipment.operation.fuel.log",
            "view_mode": "list,form",
            "domain": domain,
        }
