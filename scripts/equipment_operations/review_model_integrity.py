"""Read-only identity/pricing preflight. Use Odoo's normal -c/-d database arguments.

Run with PYTHONPATH=. from the matching Odoo 19 checkout before upgrading. Reports
only technical model/field and record IDs. Exit 1 requires a reviewed correction;
no automatic merge, deletion, renumbering, archival or financial posting occurs.
"""
import json
import sys
import odoo
from odoo.tools import config

config.parse_config(sys.argv[1:])
odoo.modules.module.initialize_sys_path()
from odoo.addons.equipment_operations_management.tools.reference_integrity import reference_collisions

with odoo.sql_db.db_connect(config['db_name'][0]).cursor() as cr:
    identities = reference_collisions(cr)
    cr.execute("SELECT to_regclass('equipment_operation_rate')")
    pricing = []
    if cr.fetchone()[0]:
        from odoo.addons.equipment_operations_commercial.tools.rate_integrity import rate_scope_collisions
        pricing = rate_scope_collisions(cr)
    # No commit: this command is strictly a diagnostic.
    result = {'identity_conflicts': identities, 'pricing_conflicts': pricing,
              'result': 'BLOCKED' if identities or pricing else 'PASS'}
print(json.dumps(result))
raise SystemExit(bool(identities or pricing))
