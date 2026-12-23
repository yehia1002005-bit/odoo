"""Verify documented access boundaries for seven profiles and legacy capabilities on isolated fixtures.

Creates temporary ordinary users, tests real ORM reads/actions and rolls back the
entire transaction. This is a bounded role sample, not independent penetration QA.
"""
import argparse
import json
from pathlib import Path
import secrets

import odoo
from odoo import api, Command, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.registry import Registry
from odoo.tools import config

ROLES = {
    'requester': 'equipment_operations_management.group_requester',
    'operator': 'equipment_operations_management.group_operator',
    'supervisor': 'equipment_operations_management.group_supervisor',
    'dispatcher': 'equipment_operations_management.group_dispatcher',
    'equipment_officer': 'equipment_operations_management.group_equipment_officer',
    'fuel_officer': 'equipment_operations_fuel.group_fuel_officer',
    'maintenance_officer': 'equipment_operations_inspection.group_maintenance',
    'safety_officer': 'equipment_operations_inspection.group_safety',
    'warehouse_officer': 'equipment_operations_fuel.group_warehouse_officer',
    'rental_officer': 'equipment_operations_commercial.group_rental_officer',
    'cost_accountant': 'equipment_operations_account.group_finance',
    'accountant': 'equipment_operations_account.group_accountant',
    'branch_manager': 'equipment_operations_management.group_branch_manager',
    'operations_director': 'equipment_operations_management.group_operations_director',
    'cfo': 'equipment_operations_account.group_cfo',
    'executive': 'equipment_operations_management.group_executive',
    'internal_auditor': 'equipment_operations_management.group_internal_auditor',
    'legacy_admin': 'equipment_operations_management.group_application_admin',
    'services': 'equipment_operations_management.group_services',
    'application_administrator': 'equipment_operations_management.group_full_admin',
}
FINANCIAL_READERS = {'cost_accountant', 'accountant', 'cfo', 'executive',
                     'internal_auditor', 'legacy_admin', 'application_administrator'}
FINANCIAL_CREATORS = {'cost_accountant', 'cfo', 'application_administrator'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--settings', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args, odoo_args = parser.parse_known_args()
    settings = json.loads(args.settings.read_text())
    assert settings.get('demo_only') is True
    assert settings['database'].startswith(('eq_accept', 'equipment_acceptance'))
    config.parse_config(odoo_args)
    assert config['db_name'] == [settings['database']]
    odoo.modules.module.initialize_sys_path()
    results = []
    with Registry(settings['database']).cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {'allowed_company_ids': [settings['ids']['company']]})
        ids = settings['ids']

        def check_denied(callback):
            try:
                with cr.savepoint():
                    callback()
            except (AccessError, UserError, ValidationError):
                return
            raise AssertionError('A forbidden action was accepted')

        for role, xmlid in ROLES.items():
            user = env['res.users'].with_context(no_reset_password=True).create({
                'name': 'ISOLATED ROLE CHECK ' + role, 'login': 'qa-role-' + secrets.token_hex(10),
                'password': secrets.token_urlsafe(32), 'company_id': ids['company'],
                'company_ids': [Command.set([ids['company']])],
                'group_ids': [Command.set(env.ref(xmlid).ids)],
                'equipment_location_ids': [Command.set([ids['site']])],
            })
            equipment = env['maintenance.equipment'].with_user(user)
            equipment.browse(ids['equipment']).read(['name'])
            checks = ['visible_equipment']
            check_denied(lambda: equipment.browse(ids['foreign_equipment']).read(['name']))
            checks.append('cross_company_rejected')
            check_denied(lambda: equipment.browse(ids['hidden_equipment']).read(['name']))
            checks.append('cross_site_rejected')
            cost = env['equipment.operation.cost'].with_user(user)
            if role in FINANCIAL_READERS:
                assert cost.browse(ids['cost']).read(['actual_amount'])[0]['actual_amount'] == 100
            else:
                check_denied(lambda: cost.browse(ids['cost']).read(['actual_amount']))
            checks.append('documented_financial_read_boundary')
            assert cost.has_access('create') == (role in FINANCIAL_CREATORS), role
            checks.append('financial_creation_segregation')
            log = env['equipment.operation.log'].with_user(user).browse(ids['log'])
            check_denied(lambda: log.write({'completed_quantity': 11}))
            checks.append('approved_history_protected')
            results.append({'role': role, 'checks': checks, 'result': 'PASS'})
        source = env['equipment.operation.log'].browse(ids['log'])
        assert source.state == 'approved' and source.completed_quantity == 10
        assert all(move.state == 'posted' for move in env['account.move'].browse(ids['invoices']))
        cr.rollback()
    result = {'roles': len(results), 'checks': sum(len(row['checks']) for row in results),
              'results': results, 'transaction_rolled_back': True,
              'scope': 'Documented generic job-role equipment/financial access sample; customer responsibility matrix and independent security acceptance remain separate.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
