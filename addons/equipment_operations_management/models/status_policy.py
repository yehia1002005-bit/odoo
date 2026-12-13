from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .equipment import EQUIPMENT_STATES


class EquipmentStatusPolicy(models.Model):
    _name = 'equipment.operation.status.policy'
    _inherit = ['equipment.operation.mixin', 'mail.thread']
    _description = 'Configurable Equipment Status'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True, tracking=True)
    code = fields.Char(required=True, tracking=True)
    sequence = fields.Integer(default=10)
    lock_revision = fields.Integer(default=0, readonly=True, copy=False)
    active = fields.Boolean(default=True)
    canonical_state = fields.Selection(EQUIPMENT_STATES, required=True, tracking=True)
    block_dispatch = fields.Boolean(default=False, tracking=True)
    allowed_next_ids = fields.Many2many(
        'equipment.operation.status.policy', 'equipment_status_transition_rel',
        'source_id', 'destination_id', check_company=True, string='Allowed Next Statuses')
    _code_unique = models.UniqueIndex('(company_id, upper(btrim(code)))',
        lambda env, diagnostics: env._('Status code must be unique per company, ignoring case and surrounding spaces.'))
    _code_nonblank = models.Constraint('CHECK(length(btrim(code)) > 0)', 'Status code cannot be blank.')

    @api.constrains('allowed_next_ids', 'company_id')
    def _check_transition_companies(self):
        for policy in self:
            if any(target.company_id != policy.company_id for target in policy.allowed_next_ids):
                raise ValidationError(_('Status transitions must remain within one company.'))

    def write(self, vals):
        self.check_access('write')
        self._lock()
        if {'canonical_state', 'company_id', 'block_dispatch'} & set(vals):
            if self.env['maintenance.equipment'].sudo().with_context(active_test=False).search_count(
                    [('operation_status_id', 'in', self.ids)], limit=1):
                # Existence only; no equipment details are exposed to policy administrators.
                raise UserError(_('Create a new status instead of changing the safety meaning of a status in use.'))
        return super().write(vals)


class EquipmentStatusEvent(models.Model):
    _name = 'equipment.operation.status.event'
    _description = 'Immutable Equipment Status History'
    _order = 'changed_at desc, id desc'

    equipment_id = fields.Many2one('maintenance.equipment', required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one('res.company', required=True, index=True)
    location_id = fields.Many2one('equipment.operation.location', ondelete='restrict', index=True)
    previous_state = fields.Selection(EQUIPMENT_STATES, required=True)
    new_state = fields.Selection(EQUIPMENT_STATES, required=True)
    previous_status = fields.Char()
    new_status = fields.Char()
    changed_at = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    actor_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    reason = fields.Text(required=True)
    source_model = fields.Char(readonly=True)
    source_id = fields.Integer(readonly=True)

    def write(self, vals):
        raise AccessError(_('Status history cannot be changed.'))

    @api.ondelete(at_uninstall=False)
    def _protect_history(self):
        raise AccessError(_('Status history cannot be deleted.'))


class EquipmentStatus(models.Model):
    _inherit = 'maintenance.equipment'

    operation_status_id = fields.Many2one('equipment.operation.status.policy', check_company=True,
                                         readonly=True, copy=False, tracking=True, ondelete='restrict')
    operation_status_event_ids = fields.One2many('equipment.operation.status.event', 'equipment_id')

    operation_dispatch_blocked = fields.Boolean(compute='_compute_operation_dispatch_blocked', string='Dispatch Hold')

    @api.depends('operation_status_id.block_dispatch')
    def _compute_operation_dispatch_blocked(self):
        for equipment in self:
            equipment.operation_dispatch_blocked = bool(equipment.operation_status_id.block_dispatch)

    @api.model
    def _available_for_dispatch_domain(self, domain):
        return domain + [('operation_state', '=', 'available'), '|',
                         ('operation_status_id', '=', False), ('operation_status_id.block_dispatch', '=', False)]

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(vals.get('operation_status_id') for vals in values):
            raise AccessError(_('Use the controlled status action to assign a configured status.'))
        return values

    def write(self, vals):
        if 'operation_status_id' in vals:
            raise AccessError(_('Use the controlled status action to assign a configured status.'))
        if 'company_id' in vals and any(e.operation_status_id and e.company_id.id != vals['company_id'] for e in self):
            raise UserError(_('Configured-status equipment must remain in its original company.'))
        return super().write(vals)

    def _record_status_event(self, previous, previous_status, reason, source=None):
        if source is not None:
            source.check_access("read")
        for equipment in self:
            # Audit append is the only elevated write: public users have no create,
            # update or delete access to the immutable history model.
            self.env['equipment.operation.status.event'].sudo().create({
                'equipment_id': equipment.id, 'company_id': equipment.company_id.id,
                'location_id': equipment.operation_location_id.id,
                'previous_state': previous[equipment.id], 'new_state': equipment.operation_state,
                'previous_status': previous_status.get(equipment.id, ''),
                'new_status': equipment.operation_status_id.display_name or '',
                'actor_id': self.env.uid, 'reason': reason,
                'source_model': source._name if source is not None and len(source) == 1 else False,
                'source_id': source.id if source is not None and len(source) == 1 else False,
            })

    def _set_operation_state(self, state, source=None):
        before = {e.id: e.operation_state for e in self}
        labels = {e.id: e.operation_status_id.display_name or '' for e in self}
        result = super()._set_operation_state(state)
        changed = self.filtered(lambda e: before[e.id] != state)
        # The business policy is an independent dimension. Retain its dispatch
        # block across technical transitions; marking broken/available cannot
        # bypass a configured transition graph.
        changed = changed.filtered(lambda e: e.operation_enabled and e.company_id)
        changed._record_status_event(before, labels, _('Controlled operational workflow'), source=source)
        return result

    def action_change_business_status(self, status_id, reason):
        self.ensure_one()
        self._require_group('group_manager')
        if not isinstance(reason, str) or not reason.strip():
            raise ValidationError(_('A reason is required for a status change.'))
        status = self.env['equipment.operation.status.policy'].browse(status_id).exists()
        status.check_access('read')
        if len(status) != 1 or not status.active or status.company_id != self.company_id:
            raise ValidationError(_('Select an active status from the equipment company.'))
        self._lock()
        # Serialize definition/transition edits against assignment of that policy.
        # A revision write forces an Odoo transaction retry for stale snapshots.
        (self.operation_status_id | status).sorted('id')._lock()
        current = self.operation_status_id
        if current and status != current and status not in current.allowed_next_ids:
            raise UserError(_('This configured status transition is not permitted.'))
        if status == current:
            return True
        before = {self.id: self.operation_state}
        labels = {self.id: current.display_name or ''}
        # Calls every existing technical/safety override. An available business
        # label can never release a critical defect or retired equipment.
        self.action_set_operation_state(status.canonical_state)
        after = {self.id: self.operation_state}
        prior_label = {self.id: self.operation_status_id.display_name or ''}
        super(EquipmentStatus, self).write({'operation_status_id': status.id})
        self._record_status_event(after, prior_label, reason.strip())
        return True

    def action_open_status_change(self):
        self.ensure_one()
        self._require_group('group_manager')
        return {'type': 'ir.actions.act_window', 'res_model': 'equipment.operation.status.change',
                'view_mode': 'form', 'target': 'new',
                'context': {'default_equipment_id': self.id}}


class StatusChange(models.TransientModel):
    _name = 'equipment.operation.status.change'
    _description = 'Change Equipment Status With Reason'

    equipment_id = fields.Many2one('maintenance.equipment', required=True)
    company_id = fields.Many2one(related='equipment_id.company_id')
    status_id = fields.Many2one('equipment.operation.status.policy', required=True,
                               domain="[('company_id', '=', company_id), ('active', '=', True)]")
    reason = fields.Text(required=True)

    def action_apply(self):
        self.ensure_one()
        self.equipment_id.action_change_business_status(self.status_id.id, self.reason)
        return {'type': 'ir.actions.act_window_close'}


class AssignmentStatusGuard(models.Model):
    _inherit = 'equipment.operation.assignment'

    def _validate_reservation(self):
        result = super()._validate_reservation()
        if any(a.equipment_id.operation_status_id.block_dispatch for a in self):
            raise ValidationError(_('The configured equipment status blocks dispatch.'))
        return result


class OrderStatusCandidates(models.Model):
    _inherit = 'equipment.operation.order'

    def _filter_dispatch_candidates(self, candidates):
        return super()._filter_dispatch_candidates(candidates).filtered(
            lambda equipment: not equipment.operation_status_id.block_dispatch)
