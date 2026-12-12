"""Explicit, reversible starter data; never fabricate approval or financial evidence."""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL


class EquipmentDemoWorkspace(models.Model):
    _name = 'equipment.operation.demo.workspace'
    _description = 'Equipment Demonstration Workspace'
    _order = 'id desc'

    name = fields.Char(required=True, readonly=True)
    owner_id = fields.Many2one('res.users', required=True, readonly=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', required=True, readonly=True, ondelete='restrict',
                                 context={'active_test': False})
    source_company_id = fields.Many2one('res.company', required=True, readonly=True, ondelete='restrict')
    record_map = fields.Json(readonly=True)
    equipment_count = fields.Integer(compute='_compute_counts')
    request_count = fields.Integer(compute='_compute_counts')
    state = fields.Selection([('active', 'Active'), ('archived', 'Archived')],
                             compute='_compute_state')
    _owner_unique = models.Constraint('UNIQUE(owner_id)', 'Only one demonstration workspace is allowed per owner.')

    @api.depends('company_id.active')
    def _compute_state(self):
        for workspace in self:
            workspace.state = 'active' if workspace.company_id.active else 'archived'

    @api.depends('record_map')
    def _compute_counts(self):
        for workspace in self:
            workspace.equipment_count = len((workspace.record_map or {}).get('maintenance.equipment', []))
            workspace.request_count = len((workspace.record_map or {}).get('equipment.operation.request', []))

    @api.model
    def _require_demo_admin(self):
        if not self.env.su and not (
                self.env.user.has_group('base.group_system') and
                self.env.user.has_group('equipment_operations_management.group_manager')):
            raise AccessError(_('Only a system administrator with equipment manager rights may manage demonstration data.'))
        for workspace in self:
            workspace.check_access('read')
            if workspace.owner_id != self.env.user:
                raise AccessError(_('Only the demonstration workspace owner may manage it.'))

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Use Generate Demonstration Data to create a protected workspace.'))

    def write(self, vals):
        raise AccessError(_('Demonstration workspace identity and generated record references are protected.'))

    @api.ondelete(at_uninstall=False)
    def _protect_workspace(self):
        raise UserError(_('Archive the demonstration workspace to preserve its audit history.'))

    @api.model
    def action_create_workspace(self):
        self._require_demo_admin()
        # Serialize repeated clicks; the revision update makes stale snapshots retry.
        self.env.cr.execute(SQL('SELECT id FROM res_users WHERE id = %s FOR NO KEY UPDATE', self.env.uid))
        self.env.cr.execute(SQL('UPDATE res_users SET equipment_lock_revision = equipment_lock_revision + 1 WHERE id = %s', self.env.uid))
        self.env.user.invalidate_recordset(['equipment_lock_revision'])
        workspace = self.search([('owner_id', '=', self.env.uid)], limit=1)
        if workspace:
            return workspace._form_action()
        source = self.env.company
        company = self.env['res.company'].with_context(default_parent_id=False).create({
            'name': _('DEMO Equipment Operations · %s', self.env.user.name),
            'currency_id': source.currency_id.id,
            'country_id': False, 'parent_id': False,
        })
        workspace = super().create({
            'name': _('DEMO Equipment Operations'), 'owner_id': self.env.uid,
            'company_id': company.id, 'source_company_id': source.id,
        })
        demo = workspace.with_company(company).with_context(
            allowed_company_ids=[company.id], tracking_disable=True,
            mail_create_nosubscribe=True, default_company_id=company.id,
        )
        records = demo._populate_samples()
        mapping = {}
        for record in records:
            mapping.setdefault(record._name, []).extend(record.ids)
        super(EquipmentDemoWorkspace, workspace).write({'record_map': mapping})
        return workspace._form_action()

    def _populate_samples(self):
        """Optional addons extend this hook with ordinary draft records."""
        self.ensure_one()
        company = self.company_id
        records = []
        def create(model, vals):
            record = self.env[model].create(dict(vals, company_id=company.id))
            records.append(record)
            return record
        yard = create('equipment.operation.location', {'name': _('DEMO Central Yard'), 'code': 'DEMO-YARD', 'kind': 'yard'})
        site = create('equipment.operation.location', {'name': _('DEMO Project Site'), 'code': 'DEMO-SITE', 'kind': 'project'})
        create('equipment.operation.location', {'name': _('DEMO Workshop'), 'code': 'DEMO-SHOP', 'kind': 'workshop'})
        hour = self.env.ref('uom.product_uom_hour')
        categories = []
        assets = []
        for index, (category_name, equipment_name, capacity) in enumerate([
                (_('DEMO Forklifts'), _('DEMO Forklift 5T'), 5),
                (_('DEMO Cranes'), _('DEMO Mobile Crane 50T'), 50),
                (_('DEMO Earthmoving'), _('DEMO Excavator'), 20),
                (_('DEMO Loading Equipment'), _('DEMO Wheel Loader'), 10),
                (_('DEMO Generators'), _('DEMO Generator 250 kVA'), 250),
                (_('DEMO Trucks'), _('DEMO Dump Truck'), 25)], start=1):
            category = create('maintenance.equipment.category', {'name': category_name, 'operation_uom_id': hour.id})
            categories.append(category)
            asset = create('maintenance.equipment', {
                'name': equipment_name, 'operation_enabled': True,
                'operation_code': f'DEMO-EQ-{index:03d}', 'category_id': category.id,
                'operation_location_id': yard.id, 'operating_capacity': capacity,
                'ownership': 'rented' if index == 5 else 'owned',
            })
            assets.append(asset)
            create('equipment.operation.meter', {'name': _('DEMO Engine Hours'), 'equipment_id': asset.id, 'uom_id': hour.id})
        operation_type = create('equipment.operation.type', {
            'name': _('DEMO Material Handling'), 'category_ids': [(6, 0, [c.id for c in categories])],
        })
        start = fields.Datetime.now() + timedelta(days=1)
        for index, category in enumerate(categories[:4]):
            create('equipment.operation.request', {
                'location_id': yard.id, 'operation_type_id': operation_type.id,
                'category_id': category.id, 'purpose': _('DEMO Training Request · %s', category.name),
                'planned_start': start + timedelta(hours=index * 2),
                'planned_end': start + timedelta(hours=index * 2 + 2),
                'target_quantity': 2, 'uom_id': hour.id,
                'note': _('Training data only. Submit and approve through the normal workflow.'),
            })
        for asset in assets[:2]:
            create('equipment.operation.transfer', {'equipment_id': asset.id, 'location_id': yard.id,
                                                    'destination_id': site.id, 'planned_date': start})
        return records

    def _lock_workspace(self):
        self.ensure_one()
        self._require_demo_admin()
        self.env.cr.execute(SQL('SELECT id FROM %s WHERE id = %s FOR UPDATE',
                                SQL.identifier(self._table), self.id))
        # Company writes below provide a repeatable-read serialization barrier.
        self.company_id.invalidate_recordset(['active'])

    def action_archive_workspace(self):
        self._lock_workspace()
        if self.company_id == self.source_company_id:
            raise UserError(_('The source company cannot be archived by this action.'))
        workspace = self.with_context(allowed_company_ids=[self.source_company_id.id])
        workspace.company_id.active = False
        return workspace._form_action()

    def action_restore_workspace(self):
        self._lock_workspace()
        self.company_id.active = True
        return self._form_action()

    def _form_action(self):
        self.ensure_one()
        self._require_demo_admin()
        # Refresh native company availability after create/archive/restore.
        action_id = self.env.ref('equipment_operations_management.action_demo_workspaces').id
        return {'type': 'ir.actions.act_url', 'res_id': self.id, 'target': 'self',
                'url': f'/odoo/action-{action_id}/{self.id}'}

    def _sample_action_ids(self):
        return {
            'maintenance.equipment': 'equipment_operations_management.action_equipment',
            'equipment.operation.request': 'equipment_operations_management.action_requests',
            'equipment.operation.transfer': 'equipment_operations_management.action_transfers',
        }

    def _open_samples(self, model):
        self.ensure_one()
        self._require_demo_admin()
        if not self.company_id.active:
            raise UserError(_('Restore the demonstration workspace before opening its records.'))
        action = self.env['ir.actions.act_window']._for_xml_id(self._sample_action_ids()[model])
        action.update({'domain': [('id', 'in', (self.record_map or {}).get(model, []))],
                       'context': {'allowed_company_ids': [self.company_id.id],
                                   'default_company_id': self.company_id.id}})
        return {'type': 'ir.actions.client', 'tag': 'equipment_demo_open', 'params': {
            'company_id': self.company_id.id, 'action': action,
            'workspace_url': self._form_action()['url'],
        }}

    def action_open_equipment(self):
        return self._open_samples('maintenance.equipment')

    def action_open_requests(self):
        return self._open_samples('equipment.operation.request')

    def action_open_transfers(self):
        return self._open_samples('equipment.operation.transfer')
