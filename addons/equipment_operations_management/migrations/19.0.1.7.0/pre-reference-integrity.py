from odoo.tools import SQL
from odoo.addons.equipment_operations_management.tools.reference_integrity import (
    existing_reference_identities, reference_collisions,
)


def migrate(cr, version):
    collisions = reference_collisions(cr)
    if collisions:
        raise RuntimeError(
            'Equipment identity upgrade blocked. Resolve case/space code collisions '
            'with retained transaction links before retrying; no records were merged: '
            + repr(collisions))
    # Replace the redundant case-sensitive constraints with the stronger native
    # UniqueIndex definitions. This migration and index creation are transactional.
    for _model, table, _column in existing_reference_identities(cr):
        cr.execute(SQL('ALTER TABLE %s DROP CONSTRAINT IF EXISTS %s',
                       SQL.identifier(table), SQL.identifier(table + '_code_unique')))
