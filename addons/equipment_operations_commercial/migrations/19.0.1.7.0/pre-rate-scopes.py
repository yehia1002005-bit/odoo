from odoo.addons.equipment_operations_commercial.tools.rate_integrity import rate_scope_collisions


def migrate(cr, version):
    duplicates = rate_scope_collisions(cr)
    if duplicates:
        raise RuntimeError('Equipment pricing upgrade blocked by overlapping active scope/priority pairs. '
                           'Archive obsolete rules or assign explicit priorities; no rates were deleted: '
                           + repr(duplicates))
