from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class CategoryReceiptPolicy(models.Model):
    _inherit = 'maintenance.equipment.category'

    receiving_inspection_required = fields.Boolean(string='Require Receiving Inspection')


class EquipmentReceipt(models.Model):
    _inherit = 'equipment.operation.transfer'

    state = fields.Selection(selection_add=[('arrived', 'Arrived / Awaiting Inspection')],
                             ondelete={'arrived': 'set default'})
    requires_receipt_inspection = fields.Boolean(readonly=True, copy=False)
    receipt_inspection_id = fields.Many2one('equipment.operation.inspection', check_company=True,
                                           ondelete='restrict', copy=False)
    arrived_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    arrived_at = fields.Datetime(readonly=True, copy=False)
    _inspection_unique = models.Constraint('UNIQUE(receipt_inspection_id)',
                                           'A receiving inspection can confirm only one transfer.')

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        if any(any(vals.get(key) for key in ('requires_receipt_inspection', 'receipt_inspection_id',
                            'arrived_by_id', 'arrived_at')) for vals in values):
            raise AccessError(_('Receiving evidence is action-controlled.'))
        return values

    def write(self, vals):
        if set(vals) & {'requires_receipt_inspection', 'arrived_by_id', 'arrived_at'}:
            raise AccessError(_('Receiving evidence is action-controlled.'))
        if 'receipt_inspection_id' in vals:
            if set(vals) != {'receipt_inspection_id'}:
                raise AccessError(_('Link receiving inspection separately from other edits.'))
            self._require_group('group_manager')
            self._lock()
            if any(t.state != 'arrived' for t in self):
                raise UserError(_('Link receiving inspection only after confirmed arrival.'))
            return self._workflow_write(vals)
        return super().write(vals)

    @api.constrains('receipt_inspection_id')
    def _check_receiving_inspection(self):
        for transfer in self.filtered('receipt_inspection_id'):
            inspection = transfer.receipt_inspection_id
            inspection.check_access('read')
            if (inspection.equipment_id != transfer.equipment_id
                    or inspection.location_id != transfer.destination_id
                    or inspection.kind != 'handover'
                    or inspection.receiving_transfer_id != transfer):
                raise ValidationError(_('Use a new handover inspection for this equipment at its confirmed destination.'))

    def action_dispatch(self):
        self._require_group('group_manager')
        self._lock()
        self.equipment_id._lock()
        # Lock the asset before looking for an open receipt so a second transfer
        # cannot escape the hold after a technical safety release.
        if self.env['equipment.operation.transfer'].sudo().search_count([
                ('equipment_id', 'in', self.equipment_id.ids), ('state', '=', 'arrived')], limit=1):
            raise UserError(_('Complete the pending equipment receipt before starting another transfer.'))
        result = super().action_dispatch()
        for transfer in self:
            transfer._workflow_write({'requires_receipt_inspection':
                transfer.equipment_id.category_id.receiving_inspection_required})
        return result

    def action_arrive(self):
        self._require_group('group_manager')
        self._lock()
        self.equipment_id._lock()
        for transfer in self:
            if (not transfer.requires_receipt_inspection or transfer.state != 'dispatched'
                    or transfer.dispatched_by_id == self.env.user):
                raise UserError(_('An independent recipient must confirm arrival of a transfer requiring inspection.'))
            transfer.equipment_id.operation_location_id = transfer.destination_id
            transfer._workflow_write({'state': 'arrived', 'arrived_by_id': self.env.uid,
                                      'arrived_at': fields.Datetime.now()})
        return True

    def action_receive(self):
        self._require_group('group_manager')
        self._lock()
        self.equipment_id._lock()
        gated = self.filtered('requires_receipt_inspection')
        for transfer in gated:
            inspection = transfer.receipt_inspection_id
            inspection.check_access('read')
            if (transfer.state != 'arrived' or transfer.dispatched_by_id == self.env.user
                    or not inspection or inspection.state not in ('approved', 'resolved')
                    or (inspection.critical_failure and inspection.state != 'resolved')):
                raise UserError(_('Complete an independently reviewed receiving inspection before confirming receipt.'))
            transfer._check_receiving_inspection()
            transfer.equipment_id._set_operation_state('available', source=transfer)
            transfer._workflow_write({'state': 'received', 'received_by_id': self.env.uid,
                                      'received_at': fields.Datetime.now()})
        others = self - gated
        if others:
            super(EquipmentReceipt, others).action_receive()
        return True


class AssignmentArrivalGuard(models.Model):
    _inherit = 'equipment.operation.assignment'

    def _validate_reservation(self):
        result = super()._validate_reservation()
        # Existence-only elevation preserves a safety block across site rules.
        if self.env['equipment.operation.transfer'].sudo().search_count([
                ('equipment_id', 'in', self.equipment_id.ids), ('state', '=', 'arrived')], limit=1):
            raise ValidationError(_('Equipment awaiting receiving inspection cannot be dispatched.'))
        return result


class ArrivalCandidates(models.Model):
    _inherit = 'equipment.operation.order'

    def _filter_dispatch_candidates(self, candidates):
        candidates = super()._filter_dispatch_candidates(candidates)
        waiting = self.env['equipment.operation.transfer'].sudo().search([
            ('equipment_id', 'in', candidates.ids), ('state', '=', 'arrived')]).equipment_id
        return candidates - waiting


class EquipmentReceiptHold(models.Model):
    _inherit = 'maintenance.equipment'

    @api.depends('operation_status_id.block_dispatch')
    def _compute_operation_dispatch_blocked(self):
        super()._compute_operation_dispatch_blocked()
        waiting = self.env['equipment.operation.transfer'].sudo().search([
            ('equipment_id', 'in', self.ids), ('state', '=', 'arrived')]).equipment_id
        for equipment in self & waiting:
            equipment.operation_dispatch_blocked = True

    @api.model
    def _available_for_dispatch_domain(self, domain):
        domain = super()._available_for_dispatch_domain(domain)
        # Limit the elevated safety lookup to equipment the current user can read.
        visible = self.search(domain)
        waiting = self.env['equipment.operation.transfer'].sudo().search([
            ('equipment_id', 'in', visible.ids), ('state', '=', 'arrived')]).equipment_id
        return domain + [('id', 'not in', waiting.ids)]


class ReceivingInspectionOrigin(models.Model):
    _inherit = 'equipment.operation.inspection'

    receiving_transfer_id = fields.Many2one('equipment.operation.transfer', check_company=True,
                                             ondelete='restrict', readonly=True, copy=False)

    @api.model
    def _prepare_create_values(self, vals_list):
        values = super()._prepare_create_values(vals_list)
        for vals in values:
            if not vals.get('receiving_transfer_id'):
                continue
            transfer = self.env['equipment.operation.transfer'].browse(vals['receiving_transfer_id'])
            transfer.check_access('read')
            transfer._lock()
            if (transfer.state != 'arrived' or vals.get('equipment_id') != transfer.equipment_id.id
                    or vals.get('location_id') != transfer.destination_id.id or vals.get('kind') != 'handover'):
                raise ValidationError(_('Create the receiving inspection only after arrival, for the transfer equipment and destination.'))
        return values

    def write(self, vals):
        if 'receiving_transfer_id' in vals:
            raise AccessError(_('The originating receiving transfer cannot be changed.'))
        return super().write(vals)
