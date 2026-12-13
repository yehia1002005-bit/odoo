"""Repeat-safe administrative reference-data import for an explicit Odoo company.

Default mode validates in a transaction and rolls it back. --apply commits once.
Existing imported records, local edits, archived records and foreign companies are
preserved. Unmapped natural-key collisions fail for review rather than merge.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import unicodedata

import odoo
from odoo import api, Command, SUPERUSER_ID
from odoo.exceptions import ValidationError
from odoo.modules.registry import Registry
from odoo.tools import config

CATALOG_PATH = Path(__file__).with_name('catalogs') / 'master_data.json'
NAMESPACE = '__import__'
NATIVE_UNIT_MARKER = 'equipment_operations.setup.v1.native_units_initialized'
REQUIRED_ADDONS = {
    'equipment_operations_management', 'equipment_operations_dashboard',
    'equipment_operations_account', 'equipment_operations_commercial',
    'equipment_operations_fuel', 'equipment_operations_inspection',
    'equipment_operations_hr', 'equipment_operations_project', 'equipment_operations_fleet',
}
TRANSACTION_MODELS = (
    'maintenance.equipment', 'equipment.operation.request', 'equipment.operation.order',
    'equipment.operation.log', 'equipment.operation.meter', 'equipment.operation.meter.reading',
    'equipment.operation.inspection', 'equipment.operation.maintenance.plan',
    'equipment.operation.cost', 'equipment.operation.rate', 'equipment.operation.operator.qualification',
    'account.move', 'stock.move', 'stock.quant', 'sale.order', 'purchase.order',
)


def normalize(value):
    return unicodedata.normalize('NFKC', value or '').strip().casefold()


class MasterDataSetup:
    def __init__(self, env, company, catalog_path=CATALOG_PATH):
        company.ensure_one()
        self.company = company
        self.env = env(context=dict(env.context, lang='en_US',
            allowed_company_ids=[company.id], active_test=False, tracking_disable=True,
            mail_create_nosubscribe=True, mail_notrack=True))
        self.catalog = json.loads(catalog_path.read_text())
        self.catalog_hash = hashlib.sha256(catalog_path.read_bytes()).hexdigest()
        self.created = Counter()
        self.preserved = Counter()
        self.records = []
        self.units = {}
        self.categories = {}

    def _ensure(self, model, kind, row, values, *, global_record=False):
        scope = 'global' if global_record else f'c{self.company.id}'
        name = f'equipment_setup_{scope}_{kind}_{row["key"]}'
        metadata = self.env['ir.model.data'].search([('module', '=', NAMESPACE), ('name', '=', name)])
        if metadata:
            if metadata.model != model:
                raise ValidationError(f'Import identity {name} belongs to a different model.')
            record = self.env[model].browse(metadata.res_id).exists()
            if not record or ('company_id' in record._fields and record.company_id != self.company):
                raise ValidationError(f'Import identity {name} is missing or belongs to another company.')
            self.preserved[model] += 1
            self.records.append(record)
            return record, False
        domain = [('company_id', '=', self.company.id)] if 'company_id' in self.env[model]._fields else []
        if model == 'equipment.operation.inspection.template.line':
            domain.append(('template_id', '=', values['template_id']))
        candidates = self.env[model].search(domain)
        key = 'default_code' if model == 'product.product' else 'code' if 'code' in values else 'name'
        expected = {normalize(values[key])}
        if key == 'name':
            expected.add(normalize(row['ar']))
        collisions = candidates.filtered(lambda record: normalize(record[key]) in expected or
            (key == 'name' and normalize(record.with_context(lang='ar_001')[key]) in expected))
        if collisions:
            raise ValidationError(f'Review existing {model} IDs {collisions.ids} before importing {name}; no automatic merge.')
        payload = dict(values)
        translated = bool(self.env[model]._fields['name'].translate)
        payload['name'] = row['name'] if translated else row['ar']
        record = self.env[model].create(payload)
        if translated:
            record.with_context(lang='ar_001').write({'name': row['ar']})
        self.env['ir.model.data'].create({'module': NAMESPACE, 'name': name,
            'model': model, 'res_id': record.id, 'noupdate': True})
        self.created[model] += 1
        self.records.append(record)
        return record, True

    def transaction_snapshot(self):
        return {model: self.env[model].search_count([]) for model in TRANSACTION_MODELS} | {
            'res.users': self.env['res.users'].search_count([]),
            'res.company': self.env['res.company'].search_count([]),
        }

    def run(self):
        installed = set(self.env['ir.module.module'].search([
            ('name', 'in', sorted(REQUIRED_ADDONS)), ('state', '=', 'installed')]).mapped('name'))
        if installed != REQUIRED_ADDONS:
            raise ValidationError('Install all nine equipment addons before using this complete profile.')
        before = self.transaction_snapshot()
        self.env['res.lang']._activate_lang('ar_001')
        initialize_units = not self.env['ir.config_parameter'].get_param(NATIVE_UNIT_MARKER)
        activated_units = []
        for key, xmlid in self.catalog['native_units'].items():
            unit = self.env.ref(xmlid).with_context(active_test=False)
            if initialize_units and not unit.active:
                unit.write({'active': True})
                activated_units.append(xmlid)
            self.units[key] = unit
        if initialize_units:
            self.env['ir.config_parameter'].set_param(NATIVE_UNIT_MARKER, 'True')
        for row in self.catalog['custom_units']:
            self.units[row['key']], _ = self._ensure('uom.uom', 'unit', row,
                {'name': row['name'], 'relative_factor': 1, 'relative_uom_id': False}, global_record=True)
        for row in self.catalog['groups'] + self.catalog['categories']:
            values = {'name': row['name'], 'company_id': self.company.id,
                'operation_uom_id': self.units['hour'].id, 'technician_user_id': False}
            if row.get('group'):
                values.update(operation_parent_id=self.categories[row['group']].id,
                    receiving_inspection_required=True, operation_employee_required=True)
            self.categories[row['key']], _ = self._ensure('maintenance.equipment.category', 'category', row, values)
        for row in self.catalog['operations']:
            self._ensure('equipment.operation.type', 'operation', row, {'name': row['name'],
                'company_id': self.company.id, 'qualification_required': True,
                'category_ids': [Command.set([self.categories[key].id for key in row['categories']])]})
        statuses = {}
        new_statuses = set()
        for number, row in enumerate(self.catalog['statuses'], 1):
            record, new = self._ensure('equipment.operation.status.policy', 'status', row,
                {'name': row['name'], 'company_id': self.company.id, 'code': 'EQ-' + row['key'].upper(),
                 'canonical_state': row['key'], 'sequence': number * 10, 'block_dispatch': row['block_dispatch']})
            statuses[row['key']] = record
            if new:
                new_statuses.add(row['key'])
        for row in self.catalog['statuses']:
            if row['key'] in new_statuses:
                statuses[row['key']].write({'allowed_next_ids': [Command.set([statuses[key].id for key in row['next']])]})
        for row in self.catalog['categories']:
            template_row = dict(row, name='Pre-operation Inspection: ' + row['name'], ar='فحص ما قبل التشغيل: ' + row['ar'])
            template, new = self._ensure('equipment.operation.inspection.template', 'inspection', template_row,
                {'name': template_row['name'], 'company_id': self.company.id, 'category_id': self.categories[row['key']].id})
            if new:
                for number, item in enumerate(self.catalog['inspection_items']['common'] + self.catalog['inspection_items'][row['group']], 1):
                    line_row = dict(item, key=row['key'] + '_' + item['key'])
                    self._ensure('equipment.operation.inspection.template.line', 'inspection_item', line_row,
                        {'name': item['name'], 'template_id': template.id, 'sequence': number * 10,
                         'critical': item['critical']})
            else:
                self.preserved['equipment.operation.inspection.template.line'] += len(template.line_ids)
        for number, (key, en, ar, group) in enumerate([
                ('supervisor', 'Independent Operations Supervisor Approval', 'اعتماد مشرف تشغيل مستقل', 'group_supervisor'),
                ('manager', 'Independent Operations Manager Approval', 'اعتماد مدير عمليات مستقل', 'group_manager')], 1):
            self._ensure('equipment.operation.approval.rule', 'approval', {'key': key, 'name': en, 'ar': ar},
                {'name': en, 'company_id': self.company.id, 'sequence': number * 10,
                 'group_id': self.env.ref('equipment_operations_management.' + group).id,
                 'minimum_hours': 0, 'minimum_equipment_count': 0})
        branch = False
        for row in self.catalog['location_templates']:
            values = {'name': row['name'], 'company_id': self.company.id, 'code': 'TPL-' + row['key'].upper(),
                'kind': row['kind'], 'active': False, 'timezone': 'UTC'}
            if branch:
                values['parent_id'] = branch.id
            record, _ = self._ensure('equipment.operation.location', 'location_template', row, values)
            if row['key'] == 'branch':
                branch = record
        for row in self.catalog['products']:
            self._ensure('product.product', 'product', row, {'name': row['name'], 'company_id': self.company.id,
                'default_code': 'EQ-' + row['key'].upper().replace('_', '-'), 'uom_id': self.units[row['unit']].id,
                'type': 'service' if row['service'] else 'consu', 'is_storable': row['storable'],
                'active': row['active'], 'sale_ok': False, 'purchase_ok': row['active'],
                'invoice_policy': 'order', 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
        for row in self.catalog['cost_rules']:
            self._ensure('equipment.operation.cost.rule', 'cost_rule', row, {'name': row['name'],
                'company_id': self.company.id, 'driver': row['driver'], 'kind': 'overhead', 'cost_behavior': 'fixed'})
        after = self.transaction_snapshot()
        if after != before:
            raise ValidationError('Reference setup must not create equipment, transactions, operator evidence or user accounts.')
        return {'catalog_version': self.catalog['version'], 'catalog_sha256': self.catalog_hash,
            'company_id': self.company.id, 'created': dict(self.created), 'preserved': dict(self.preserved),
            'created_total': sum(self.created.values()), 'preserved_total': sum(self.preserved.values()), 'native_units_activated': activated_units,
            'native_units_reused': len(self.catalog['native_units']), 'transaction_counts_unchanged': True,
            'scope': 'Company reference configuration; no physical equipment, stock, invoices, amounts, rates or invented qualifications.',
            'pending_business_inputs': ['Company legal/country/currency and tax/account validation',
                'Actual sites/timezones and named site responsibility before activating location templates',
                'Two different qualified approval users and actual operator/employee qualifications',
                'Review category checklists against manufacturer and safety requirements',
                'Approve service prices/taxes/accounts before activating service templates',
                'Actual equipment, meter baselines, OEM maintenance intervals and measured consumption standards']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--company-id', type=int, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args, odoo_args = parser.parse_known_args()
    config.parse_config(odoo_args)
    assert odoo.release.series == '19.0', 'Use the verified Odoo 19 runtime'
    odoo.modules.module.initialize_sys_path()
    database = config['db_name'][0]
    with Registry(database).cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        company = env['res.company'].browse(args.company_id).exists()
        if not company or not company.active:
            raise ValidationError('Select one existing active company explicitly.')
        result = MasterDataSetup(env, company).run()
        result.update(database=database, mode='applied' if args.apply else 'validation_rolled_back')
        if args.apply:
            cr.commit()
        else:
            cr.rollback()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
