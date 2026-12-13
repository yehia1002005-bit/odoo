"""Read-only identity preflight shared by upgrades and release verification."""
from odoo.tools import SQL

REFERENCE_IDENTITIES = (
    ('maintenance.equipment', 'maintenance_equipment', 'operation_code'),
    ('equipment.operation.location', 'equipment_operation_location', 'code'),
    ('equipment.operation.status.policy', 'equipment_operation_status_policy', 'code'),
)


def existing_reference_identities(cr):
    for identity in REFERENCE_IDENTITIES:
        cr.execute("SELECT to_regclass(%s)", (identity[1],))
        if cr.fetchone()[0]:
            yield identity


def reference_collisions(cr):
    issues = []
    for model, table, column in existing_reference_identities(cr):
        cr.execute(SQL(
            """SELECT company_id, array_agg(id ORDER BY id)
               FROM %s WHERE %s IS NOT NULL
               GROUP BY company_id, upper(btrim(%s)) HAVING count(*) > 1""",
            SQL.identifier(table), SQL.identifier(column), SQL.identifier(column)))
        for company_id, ids in cr.fetchall():
            issues.append({'model': model, 'field': column, 'company_id': company_id, 'ids': ids})
        cr.execute(SQL("SELECT id FROM %s WHERE %s IS NOT NULL AND length(btrim(%s)) = 0",
                       SQL.identifier(table), SQL.identifier(column), SQL.identifier(column)))
        blank_ids = [row[0] for row in cr.fetchall()]
        if blank_ids:
            issues.append({'model': model, 'field': column, 'kind': 'blank', 'ids': blank_ids})
    return issues
