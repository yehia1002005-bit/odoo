from odoo import api, fields, models, _


class EquipmentWorkspaceHeading(models.TransientModel):
    _inherit = 'equipment.operation.dashboard'

    workspace_title = fields.Char(compute='_compute_workspace_heading')
    workspace_description = fields.Char(compute='_compute_workspace_heading')

    @api.depends_context('lang')
    @api.depends('perspective')
    def _compute_workspace_heading(self):
        headings = {
            'fuel': (_('Fuel and Energy Control'), _('Approve requests, trace physical issues and review independently measured consumption.')),
            'finance': (_('Financial Control and Profitability'), _('Review posted service revenue and traceable cost allocations in company currency.')),
            'cost': (_('Operating Cost Intelligence'), _('Separate posted costs from estimates and inspect the original accounting evidence.')),
            'commercial': (_('Equipment Billing Control'), _('Follow approved services through quotations, partial invoicing and credit notes.')),
        }
        for dashboard in self:
            dashboard.workspace_title, dashboard.workspace_description = headings.get(dashboard.perspective,
                (_('Equipment Operations Overview'), _('Live availability, approved work, and equipment readiness.')))
