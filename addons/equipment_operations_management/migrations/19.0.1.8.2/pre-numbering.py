from odoo.addons.equipment_operations_management.numbering import repair_legacy_placeholders


def migrate(cr, version):
    repair_legacy_placeholders(cr)
