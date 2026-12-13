"""Read-only overlap diagnostic, independent of ORM record visibility."""

def rate_scope_collisions(cr):
    cr.execute("""SELECT a.id, b.id FROM equipment_operation_rate a
        JOIN equipment_operation_rate b ON a.id < b.id
        AND a.company_id=b.company_id AND a.sequence=b.sequence
        AND a.category_id IS NOT DISTINCT FROM b.category_id
        AND a.customer_id IS NOT DISTINCT FROM b.customer_id
        AND a.location_id IS NOT DISTINCT FROM b.location_id
        AND a.operation_type_id IS NOT DISTINCT FROM b.operation_type_id
        AND a.valid_from <= b.valid_until AND b.valid_from <= a.valid_until
        WHERE a.active AND b.active ORDER BY a.id, b.id""")
    return cr.fetchall()
