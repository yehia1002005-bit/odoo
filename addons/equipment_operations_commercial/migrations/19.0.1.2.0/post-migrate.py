from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if "sale_line_ids" in env["account.move.line"]._fields:
        lines = env["account.move.line"].search(
            [
                ("equipment_operation_equipment_id", "!=", False),
                ("equipment_revenue_kind", "=", False),
                ("sale_line_ids.equipment_operation_log_id", "!=", False),
            ]
        )
        # Classification only: retain posted amounts, quantities and journal identity.
        # Bypass only the commercial posted-evidence freeze for this verified upgrade.
        from odoo.addons.equipment_operations_commercial.models.invoice_control import (
            AccountMoveLine,
        )

        super(AccountMoveLine, lines).write({"equipment_revenue_kind": "service"})
