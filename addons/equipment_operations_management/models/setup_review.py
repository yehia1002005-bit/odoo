"""Read-only configuration observations; never substitute for customer acceptance."""
from markupsafe import Markup

from odoo import api, fields, models, _
from odoo.exceptions import AccessError


def _distinct_reviewers(candidate_sets):
    """Maximum bipartite matching, rather than greedily consuming a manager."""
    assigned = {}

    def match(tier, seen):
        for user in sorted(candidate_sets[tier]):
            if user in seen:
                continue
            seen.add(user)
            if user not in assigned or match(assigned[user], seen):
                assigned[user] = tier
                return True
        return False

    return all(match(tier, set()) for tier in range(len(candidate_sets)))


class EquipmentSetupReview(models.TransientModel):
    _name = 'equipment.operation.setup.review'
    _description = 'Equipment Operations Setup Review'

    name = fields.Char(compute='_compute_name')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    check_results = fields.Json(compute='_compute_review')
    report_html = fields.Html(compute='_compute_review', string='Setup Findings', sanitize=True)

    @api.depends('company_id.name')
    @api.depends_context('lang')
    def _compute_name(self):
        for review in self:
            review.name = _('Operational Setup Review · %s', review.company_id.name or '')

    def _check_review_access(self):
        if not self.env.su and not self.env.user.has_group('equipment_operations_management.group_full_admin') and not (self.env.user.has_group('base.group_system') and
                self.env.user.has_group('equipment_operations_management.group_manager')):
            raise AccessError(_('Setup review requires full equipment administration or system and equipment management rights.'))
        if any(company not in self.env.companies for company in self.company_id):
            raise AccessError(_('Select a company from your allowed companies.'))

    @api.constrains('company_id')
    def _check_company_scope(self):
        self._check_review_access()

    def _observations(self):
        self.ensure_one()
        self._check_review_access()
        company = self.company_id
        env = self.env(context=dict(self.env.context, allowed_company_ids=[company.id], active_test=True))
        checks = []

        def add(key, label, state, message, count=None):
            checks.append(dict(key=key, label=label, state=state, message=message, count=count))

        def count_check(key, label, model, domain, message, missing=False):
            if model not in env or not env[model].has_access('read'):
                add(key, label, 'unverified', _('Read access or the optional application is unavailable.'))
                return
            count = env[model].search_count([('company_id', '=', company.id)] + domain)
            passed = count == 0 if missing else count > 0
            add(key, label, 'observed' if passed else 'attention', message, count)

        add('identity', _('Company Identity'), 'review',
            _('Confirm the legal name, country, currency, tax details and logo with the organization.'))
        missing_responsible = [('responsible_id', '=', False)]
        managed_equipment = [('operation_enabled', '=', True)]
        missing_meter = managed_equipment + [('primary_operation_meter_id', '=', False)]
        today = fields.Date.context_today(self)
        current_dates = [('valid_from', '<=', today), ('valid_until', '>=', today)]
        priced_dates = current_dates + [('price_unit', '>', 0)]
        count_check('locations', _('Active Operating Locations'), 'equipment.operation.location', [],
                    _('Activate actual locations after confirming their time zones and responsible users.'))
        count_check('location_responsible', _('Location Responsibilities'), 'equipment.operation.location',
                    missing_responsible, _('Every active location needs a responsible user.'), missing=True)
        count_check('equipment', _('Managed Equipment'), 'maintenance.equipment', managed_equipment,
                    _('Register actual equipment and verify its location, category and opening readings.'))
        count_check('meters', _('Equipment Meter Setup'), 'maintenance.equipment',
                    missing_meter,
                    _('Review managed equipment without a primary meter; confirm whether measurement is required.'), missing=True)
        rules = env['equipment.operation.approval.rule'].search([])
        sites = env['equipment.operation.location'].search([])
        operations = env['equipment.operation.type'].search([])
        # Read protected memberships only for company coverage counts. Never return user records.
        users = env['res.users'].sudo().search([('active', '=', True), ('share', '=', False),
                                        ('company_ids', 'in', company.id)])
        dispatcher = env.ref('equipment_operations_management.group_dispatcher')
        candidates = users.filtered(lambda user: dispatcher in user.all_group_ids)
        missing_roles = sum(not any(rule.group_id in user.all_group_ids for user in candidates) for rule in rules)
        add('approval_roles', _('Approval Role Coverage'),
            'attention' if not rules or missing_roles else 'observed',
            _('Active tiers without an eligible internal user are counted. This does not grant permissions.'), missing_roles)
        blocked = 0
        for site in sites:
            ancestors = set(int(part) for part in site.parent_path.split('/') if part)
            local_users = candidates.filtered(lambda user: not user.equipment_location_ids or
                bool(ancestors.intersection(user.equipment_location_ids.ids)))
            for operation in operations:
                applicable = rules.filtered(lambda rule: (not rule.location_id or rule.location_id == site) and
                    (not rule.operation_type_id or rule.operation_type_id == operation))
                sets = [{user.id for user in local_users if rule.group_id in user.all_group_ids} for rule in applicable]
                if not applicable or not _distinct_reviewers(sets):
                    blocked += 1
        add('independent_reviewers', _('Independent Approval Coverage'),
            'unverified' if not sites or not operations else 'attention' if blocked else 'observed',
            _('Counts location and operation combinations lacking distinct eligible reviewers. Requesters are still excluded on each actual request.'), blocked)
        count_check('qualifications', _('Current Operator Qualifications'), 'equipment.operation.operator.qualification',
                    current_dates,
                    _('Validate certificates and match qualified operators to actual equipment categories.'))
        if 'equipment.operation.rate' in env:
            count_check('rates', _('Current Service Rates'), 'equipment.operation.rate',
                        priced_dates,
                        _('Approve actual prices, currencies, units, customer terms and tax configuration.'))
        if 'equipment.operation.cost.rule' in env:
            count_check('cost_rules', _('Cost Distribution Rules'), 'equipment.operation.cost.rule', [],
                        _('Confirm allocation drivers and reconcile source expenses without duplicate journals.'))
        if 'equipment.operation.inspection.template' in env:
            count_check('inspection_templates', _('Inspection Templates'), 'equipment.operation.inspection.template', [],
                        _('The safety officer must approve category checklists against manufacturer requirements.'))
        gates = [
            {'key': 'financial_acceptance', 'label': _('Financial Configuration Acceptance'),
             'message': _('Finance must approve taxes, accounts, service terms and cost completeness.')},
            {'key': 'safety_acceptance', 'label': _('Safety and Field Acceptance'),
             'message': _('Safety and operations must review certificates, checklists, shifts and actual mobile devices.')},
            {'key': 'enterprise_acceptance', 'label': _('Enterprise Integration Acceptance'),
             'message': _('Validate the implemented optional bridges on licensed Odoo 19 Enterprise. Native application installation alone is insufficient.')},
            {'key': 'staging_acceptance', 'label': _('Staging and Independent Acceptance'),
             'message': _('Record Odoo.sh staging installation, upgrade, restore, representative load and independent security acceptance.')},
        ]
        for gate in gates:
            add(gate['key'], gate['label'], 'review', gate['message'])
        return checks

    @api.depends('company_id')
    def _compute_review(self):
        states = {'observed': _('Observed'), 'attention': _('Action Required'),
                  'unverified': _('Not Verified'), 'review': _('Approval Required')}
        for review in self:
            if not review.company_id:
                review.check_results = []
                review.report_html = False
                continue
            checks = review._observations()
            review.check_results = checks
            rows = Markup('').join(Markup('<tr><th>%s</th><td>%s</td><td>%s</td><td>%s</td></tr>') %
                (line['label'], states[line['state']], '—' if line['count'] is None else line['count'], line['message']) for line in checks)
            review.report_html = Markup('<div class="o_equipment_workspace"><p>%s</p><table class="table table-sm table-bordered"><thead><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table></div>') % (
                _('Findings reflect records visible to your user. Observed configuration is not production approval; refresh after making changes.'),
                _('Check'), _('Status'), _('Record Count'), _('Required Follow-up'), rows)

    def action_refresh(self):
        self.ensure_one()
        self.check_access('read')
        self._check_review_access()
        self.invalidate_recordset(['check_results', 'report_html'])
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'target': 'current'}
