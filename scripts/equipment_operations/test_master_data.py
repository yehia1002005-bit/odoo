"""ORM acceptance for the reference import; disposable database only, always rollback."""
import argparse
import json
from pathlib import Path

import odoo
from odoo import api, SUPERUSER_ID
from odoo.exceptions import ValidationError
from odoo.modules.registry import Registry
from odoo.tools import config

from configure_master_data import MasterDataSetup, NAMESPACE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args, odoo_args = parser.parse_known_args()
    config.parse_config(odoo_args)
    database = config['db_name'][0]
    assert database.startswith(('eq_', 'equipment_master')) and database != 'equipment_operations'
    odoo.modules.module.initialize_sys_path()
    checks = []
    with Registry(database).cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {'active_test': False, 'lang': 'en_US'})
        company = env['res.company'].browse(1)
        setup = MasterDataSetup(env, company)
        before = setup.transaction_snapshot()
        result = setup.run()
        assert result['created_total'] == 256, result['created']
        checks.append('full_company_reference_catalog_256_records')
        assert setup.transaction_snapshot() == before
        checks.append('no_equipment_operating_financial_stock_or_user_transactions')
        categories = setup.categories
        leaves = setup.catalog['categories']
        assert len(categories) == 24 and not any(record.technician_user_id for record in categories.values())
        assert all(categories[row['key']].operation_parent_id == categories[row['group']] for row in leaves)
        assert all(categories[row['key']].operation_employee_required and categories[row['key']].receiving_inspection_required for row in leaves)
        checks.append('hierarchical_categories_and_receiving_employee_controls')
        operations = setup.env['equipment.operation.type'].search([('company_id', '=', company.id)])
        assert len(operations) == 12 and all(operations.mapped('qualification_required'))
        assert all(record.category_ids and all(c.company_id == company for c in record.category_ids) for record in operations)
        checks.append('qualified_category_scoped_operation_types')
        statuses = setup.env['equipment.operation.status.policy'].search([('company_id', '=', company.id)])
        assert len(statuses) == 11
        assert all(record.block_dispatch for record in statuses if record.canonical_state != 'available')
        retired = statuses.filtered(lambda record: record.canonical_state == 'disposed')
        broken = statuses.filtered(lambda record: record.canonical_state == 'broken')
        assert not retired.allowed_next_ids and 'available' not in broken.allowed_next_ids.mapped('canonical_state')
        assert all(target.company_id == company for status in statuses for target in status.allowed_next_ids)
        checks.append('controlled_company_status_graph_and_retirement_terminal')
        templates = setup.env['equipment.operation.inspection.template'].search([('company_id', '=', company.id)])
        assert len(templates) == 19 and all(len(row.line_ids) == 9 for row in templates)
        assert all(any(template.line_ids.mapped('critical')) for template in templates)
        checks.append('category_specific_checklists_with_critical_items')
        locations = setup.env['equipment.operation.location'].search([('company_id', '=', company.id)])
        products = setup.env['product.product'].search([('company_id', '=', company.id)])
        assert len(locations) == 4 and not any(locations.mapped('active'))
        assert len(products) == 6 and len(products.filtered('active')) == 3
        assert not any(products.mapped('sale_ok'))
        assert all(product.uom_id == setup.units['litre'] for product in products.filtered('is_storable'))
        assert all(not unit.relative_uom_id for key, unit in setup.units.items() if key in ('trip', 'cycle', 'pallet', 'container'))
        checks.append('native_units_reused_and_unverified_locations_services_inactive')
        approval = setup.env['equipment.operation.approval.rule'].search([('company_id', '=', company.id)], order='sequence')
        assert len(approval) == 2 and len(approval.group_id) == 2 and all(approval.mapped('active'))
        assert not any(approval.mapped('minimum_hours')) and not any(approval.mapped('minimum_equipment_count'))
        checks.append('two_distinct_unconditional_approval_tiers_no_invented_limits')
        assert categories['forklift'].name == 'Forklifts'
        assert categories['forklift'].with_context(lang='ar_001').name == 'الرافعات الشوكية'
        assert products.filtered(lambda record: record.default_code == 'EQ-DIESEL').with_context(lang='ar_001').name == 'وقود الديزل'
        checks.append('native_translated_arabic_and_english_record_values')
        metadata = setup.env['ir.model.data']
        domain = [('module', '=', NAMESPACE), ('name', '=like', 'equipment_setup_%')]
        identity = {row.name: (row.model, row.res_id) for row in metadata.search(domain)}
        repeated = MasterDataSetup(env, company).run()
        assert repeated['created_total'] == 0
        assert identity == {row.name: (row.model, row.res_id) for row in metadata.search(domain)}
        checks.append('repeat_import_preserves_all_external_record_identities')
        categories['forklift'].with_context(lang='ar_001').write({'name': 'اسم محلي محفوظ', 'technician_user_id': 2})
        hour_service = products.filtered(lambda record: record.default_code == 'EQ-HOUR-SERVICE')
        hour_service.write({'active': True, 'sale_ok': True, 'list_price': 475})
        statuses.filtered(lambda record: record.canonical_state == 'available').write({'allowed_next_ids': [(6, 0, broken.ids)]})
        setup.units['kilometer'].write({'active': False})
        approval[1].write({'active': False})
        repeated = MasterDataSetup(env, company).run()
        assert repeated['created_total'] == 0
        assert categories['forklift'].with_context(lang='ar_001').name == 'اسم محلي محفوظ'
        assert categories['forklift'].technician_user_id.id == 2
        assert hour_service.active and hour_service.sale_ok and hour_service.list_price == 475
        assert not setup.units['kilometer'].active and not approval[1].active
        assert statuses.filtered(lambda record: record.canonical_state == 'available').allowed_next_ids == broken
        checks.append('preserves_local_names_prices_archival_and_transition_policy_edits')
        foreign = env['res.company'].create({'name': 'ISOLATED MASTER DATA COLLISION TEST'})
        collision = env['maintenance.equipment.category'].create({'name': 'Warehouse and Yard Handling', 'company_id': foreign.id})
        try:
            with cr.savepoint():
                MasterDataSetup(env, foreign).run()
        except ValidationError as error:
            assert 'no automatic merge' in str(error)
        else:
            raise AssertionError('A natural-key collision must be explicitly reviewed')
        assert collision.exists() and collision.company_id == foreign
        assert not metadata.search([('module', '=', NAMESPACE), ('name', '=like', f'equipment_setup_c{foreign.id}_%')])
        assert all(record.company_id == company for record in categories.values())
        checks.append('foreign_company_collision_aborts_without_merge_or_partial_configuration')
        cr.rollback()
    result = {'database': database, 'checks': len(checks), 'results': [
        {'check': name, 'result': 'PASS'} for name in checks], 'transaction_rolled_back': True}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
