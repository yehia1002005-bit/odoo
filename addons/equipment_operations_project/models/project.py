from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class OperationRequest(models.Model):
    _inherit = "equipment.operation.request"

    project_id = fields.Many2one(
        "project.project", check_company=True, ondelete="restrict"
    )
    task_id = fields.Many2one("project.task", check_company=True, ondelete="restrict")

    @api.constrains("project_id", "task_id")
    def _check_task_project(self):
        for request in self:
            if request.task_id and request.task_id.project_id != request.project_id:
                raise ValidationError(
                    _("Selected task must belong to the selected project.")
                )


class AnalyticLine(models.Model):
    _inherit = "account.analytic.line"

    equipment_operation_order_id = fields.Many2one(
        "equipment.operation.order", check_company=True, ondelete="restrict", index=True
    )

    @api.constrains("equipment_operation_order_id", "project_id")
    def _check_operation_project(self):
        for line in self:
            if (
                line.equipment_operation_order_id
                and line.project_id
                != line.equipment_operation_order_id.request_id.project_id
            ):
                raise ValidationError(
                    _("Human timesheet must use the work order project.")
                )


class ProjectDashboard(models.TransientModel):
    _inherit = "equipment.operation.dashboard"

    project_id = fields.Many2one("project.project", check_company=True)

    def _request_filters(self):
        domain = super()._request_filters()
        if self.project_id:
            domain.append(("project_id", "=", self.project_id.id))
        return domain

    def _has_activity_filter(self):
        return bool(self.project_id) or super()._has_activity_filter()

    @api.depends("project_id")
    def _compute_activity_scope(self):
        return super()._compute_activity_scope()

    @api.depends("project_id")
    def _compute_metrics(self):
        return super()._compute_metrics()

    @api.depends("project_id")
    def _compute_insights(self):
        return super()._compute_insights()

    @api.depends("project_id")
    def _compute_energy_rows(self):
        parent = getattr(super(), "_compute_energy_rows", None)
        if parent:
            return parent()
        return None

    @api.depends("project_id")
    def _compute_commercial_queue(self):
        parent = getattr(super(), "_compute_commercial_queue", None)
        if parent:
            return parent()
        return None

    @api.depends('project_id')
    def _compute_fuel_workspace(self):
        parent = getattr(super(), '_compute_fuel_workspace', None)
        return parent() if parent else None

    @api.depends('project_id')
    def _compute_finance_workspace(self):
        parent = getattr(super(), '_compute_finance_workspace', None)
        return parent() if parent else None

    @api.depends('project_id')
    def _compute_billing_workspace(self):
        parent = getattr(super(), '_compute_billing_workspace', None)
        return parent() if parent else None
