from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class EquipmentServiceAgreement(models.Model):
    _name = 'equipment.operation.service.agreement'
    _inherit = 'equipment.operation.document'
    _description = 'Equipment Warranty and Maintenance Agreement'

    state = fields.Selection([('draft', 'Draft'), ('active', 'Active'),
                              ('closed', 'Closed'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, readonly=True, tracking=True)
    kind = fields.Selection([('warranty', 'Warranty'), ('maintenance', 'Maintenance Contract')],
                            required=True, default='maintenance', tracking=True)
    equipment_id = fields.Many2one('maintenance.equipment', required=True, check_company=True,
                                   ondelete='restrict', tracking=True)
    supplier_id = fields.Many2one('res.partner', required=True, check_company=True, ondelete='restrict')
    renewed_from_id = fields.Many2one('equipment.operation.service.agreement', check_company=True,
                                      ondelete='restrict', readonly=True, copy=False)
    contract_reference = fields.Char(required=True, tracking=True)
    date_start = fields.Date(required=True, tracking=True)
    date_end = fields.Date(required=True, tracking=True)
    terms = fields.Text(required=True, tracking=True)
    coverage_limit = fields.Monetary(currency_field='currency_id', help='Contractual limit; not a posted expense.')
    currency_id = fields.Many2one('res.currency', required=True, default=lambda self: self.env.company.currency_id)
    approved_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    closed_reason = fields.Text(readonly=True, copy=False)
    coverage_status = fields.Selection([('future', 'Not Started'), ('covered', 'Covered'), ('expired', 'Expired'), ('inactive', 'Inactive')], compute='_compute_coverage_status')
    maintenance_request_ids = fields.One2many('maintenance.request', 'equipment_service_agreement_id')
    _period = models.Constraint('CHECK(date_end >= date_start)', 'Agreement end cannot precede its start.')
    _limit = models.Constraint('CHECK(coverage_limit >= 0)', 'Coverage limit cannot be negative.')
    _reference = models.Constraint('UNIQUE(company_id, supplier_id, contract_reference)',
                                  'Agreement reference must be unique per supplier and company.')

    def _compute_coverage_status(self):
        today = fields.Date.today()
        for agreement in self:
            agreement.coverage_status = ('inactive' if agreement.state != 'active' else
                'future' if today < agreement.date_start else
                'expired' if today > agreement.date_end else 'covered')

    @api.model
    def _cron_agreement_renewals(self):
        from datetime import timedelta
        agreements = self.search([('state', '=', 'active'), ('date_end', '<=', fields.Date.today() + timedelta(days=30))])
        todo = self.env.ref('mail.mail_activity_data_todo')
        for agreement in agreements:
            if agreement.approved_by_id.active and not agreement.activity_ids.filtered(
                    lambda a: a.activity_type_id == todo and a.date_deadline == agreement.date_end
                    and a.user_id == agreement.approved_by_id):
                agreement.activity_schedule('mail.mail_activity_data_todo', user_id=agreement.approved_by_id.id,
                    date_deadline=agreement.date_end, summary=_('Review equipment service agreement renewal'))

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(any(vals.get(key) for key in ('approved_by_id', 'approved_at', 'closed_reason')) for vals in values):
            raise AccessError(_('Agreement approval evidence is action-controlled.'))
        return values

    @api.constrains('equipment_id', 'location_id')
    def _check_location(self):
        for agreement in self:
            if agreement.equipment_id.operation_location_id != agreement.location_id:
                raise ValidationError(_('Agreement site must match the equipment site when configured.'))

    def write(self, vals):
        if set(vals) & {'approved_by_id', 'approved_at', 'closed_reason', 'renewed_from_id'}:
            raise AccessError(_('Agreement approval evidence is action-controlled.'))
        return super().write(vals)

    @api.constrains('renewed_from_id', 'equipment_id', 'company_id', 'date_start', 'kind', 'supplier_id')
    def _check_renewal_source(self):
        for agreement in self.filtered('renewed_from_id'):
            previous = agreement.renewed_from_id
            previous.check_access('read')
            if (previous.state not in ('active', 'closed') or previous.equipment_id != agreement.equipment_id
                    or previous.company_id != agreement.company_id or previous.kind != agreement.kind
                    or previous.supplier_id != agreement.supplier_id or agreement.date_start <= previous.date_end):
                raise ValidationError(_('Renewals must continue the same equipment, company, supplier and coverage kind after the previous period.'))

    def _require_agreement_manager(self):
        if not self.env.su and not self.env.user.has_group('equipment_operations_management.group_manager'):
            raise AccessError(_('Only an equipment operations manager may approve or close an agreement.'))
        self.check_access('write')

    def action_activate(self):
        self._require_agreement_manager()
        self._lock()
        if any(a.state != 'draft' or a.create_uid == self.env.user for a in self):
            raise UserError(_('An independent manager must activate a draft agreement.'))
        return self._workflow_write({'state': 'active', 'approved_by_id': self.env.uid,
                                     'approved_at': fields.Datetime.now()})

    def action_close(self, reason):
        self._require_agreement_manager()
        if not isinstance(reason, str) or not reason.strip():
            raise ValidationError(_('A reason is required to close an agreement.'))
        self._transition('closed', {'active'}, 'group_manager')
        return self._workflow_write({'closed_reason': reason.strip()})

    def action_cancel(self):
        return self._transition('cancelled', {'draft'}, 'group_manager')

    def action_open_close(self):
        self.ensure_one()
        self._require_group('group_manager')
        return {'type': 'ir.actions.act_window', 'res_model': 'equipment.operation.agreement.close',
                'view_mode': 'form', 'target': 'new', 'context': {'default_agreement_id': self.id}}

    def action_renew(self):
        self.ensure_one()
        self._require_group('group_manager')
        if self.state not in ('active', 'closed'):
            raise UserError(_('Only active or closed agreements can be renewed.'))
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'form',
                'target': 'current', 'context': {'default_equipment_id': self.equipment_id.id,
                'default_location_id': self.equipment_id.operation_location_id.id,
                'default_supplier_id': self.supplier_id.id, 'default_kind': self.kind,
                'default_terms': self.terms, 'default_currency_id': self.currency_id.id,
                'default_renewed_from_id': self.id}}

    def action_new_maintenance(self):
        self.ensure_one()
        self.check_access('read')
        if self.state != 'active' or not self.date_start <= fields.Date.today() <= self.date_end:
            raise UserError(_('Select an active agreement covering the maintenance date.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'maintenance.request',
                'view_mode': 'form', 'target': 'current', 'context': {
                    'default_equipment_id': self.equipment_id.id,
                    'default_equipment_service_agreement_id': self.id}}


class MaintenanceAgreementLink(models.Model):
    _inherit = 'maintenance.request'

    equipment_service_agreement_id = fields.Many2one('equipment.operation.service.agreement',
                                                    check_company=True, ondelete='restrict', copy=False)

    @api.constrains('equipment_service_agreement_id', 'equipment_id', 'company_id', 'request_date')
    def _check_service_agreement(self):
        for request in self:
            agreement = request.equipment_service_agreement_id
            if not agreement:
                continue
            agreement.check_access('read')
            agreement._lock()
            # Existing references survive closure; a new association is checked
            # by create/write below, while identity and period always stay valid.
            if agreement.equipment_id != request.equipment_id or not request.request_date or not (
                    agreement.date_start <= request.request_date <= agreement.date_end):
                raise ValidationError(_('The agreement must cover this equipment and maintenance date.'))

    def _require_service_coverage_role(self):
        if not self.env.su and not self.env.user.has_group('equipment_operations_inspection.group_maintenance'):
            raise AccessError(_('Only maintenance officers may change service agreement associations.'))

    @api.model_create_multi
    def create(self, vals_list):
        requests = super().create(vals_list)
        for request in requests.filtered('equipment_service_agreement_id'):
            request._require_service_coverage_role()
            agreement = request.equipment_service_agreement_id
            agreement.check_access('read')
            agreement._lock()
            if agreement.state != 'active':
                raise ValidationError(_('New maintenance associations require an active agreement.'))
        return requests

    def write(self, vals):
        if 'equipment_service_agreement_id' in vals or ({'equipment_id', 'request_date'} & set(vals) and any(self.mapped('equipment_service_agreement_id'))):
            self._require_service_coverage_role()
        if {'equipment_id', 'request_date'} & set(vals) and any(
                request.stage_id.done and request.equipment_service_agreement_id for request in self):
            raise AccessError(_('Completed maintenance coverage cannot be reassigned.'))
        if 'equipment_service_agreement_id' in vals:
            if any(request.stage_id.done and request.equipment_service_agreement_id.id != vals['equipment_service_agreement_id'] for request in self):
                raise AccessError(_('Completed maintenance coverage cannot be reassigned.'))
            if vals['equipment_service_agreement_id']:
                agreement = self.env['equipment.operation.service.agreement'].browse(vals['equipment_service_agreement_id'])
                agreement.check_access('read')
                agreement._lock()
                if agreement.state != 'active':
                    raise ValidationError(_('New maintenance associations require an active agreement.'))
        return super().write(vals)


class AgreementClose(models.TransientModel):
    _name = 'equipment.operation.agreement.close'
    _description = 'Close Service Agreement With Reason'

    agreement_id = fields.Many2one('equipment.operation.service.agreement', required=True)
    reason = fields.Text(required=True)

    def action_apply(self):
        self.ensure_one()
        self.agreement_id.action_close(self.reason)
        return {'type': 'ir.actions.act_window_close'}
