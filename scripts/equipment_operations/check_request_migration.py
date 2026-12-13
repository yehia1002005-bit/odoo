"""Exercise the real 1.8 migration on isolated acceptance records, then roll back."""
import argparse
import importlib.util
import json
from pathlib import Path

import odoo
from odoo import api, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.tools import config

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
path = Path(__file__).resolve().parents[2] / 'addons/equipment_operations_management/migrations/19.0.1.8.0/post-request-dispatch.py'
spec = importlib.util.spec_from_file_location('equipment_dispatch_migration', path)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)
with Registry(settings['database']).cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {})
    planning = env['equipment.operation.request'].browse(settings['ids']['assigned_request'])
    terminal = env['equipment.operation.request'].browse(settings['ids']['request'])
    order_ids = planning.order_ids.ids
    invoice_ids = settings['ids']['invoices']
    planning._workflow_write({'state': 'scheduled'})
    env.flush_all()
    migration.migrate(cr, '19.0.1.7.0')
    env.invalidate_all()
    assert planning.state == 'assigned'
    assert planning.order_ids.ids == order_ids
    assert terminal.state == 'closed'
    assert all(move.state == 'posted' for move in env['account.move'].browse(invoice_ids))
    result = {'legacy_scheduled_to_assigned': 'PASS', 'closed_request_preserved': 'PASS',
              'existing_order_links_preserved': 'PASS', 'posted_invoices_preserved': 'PASS',
              'transaction_rolled_back': True}
    cr.rollback()
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
