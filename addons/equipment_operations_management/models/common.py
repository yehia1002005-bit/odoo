from odoo import fields, models, _
from odoo.exceptions import AccessError
from odoo.tools import SQL


def _lock_revision(records, field="lock_revision"):
    """Serialize a technical aggregate without changing its business ownership."""
    records.check_access("read")
    records.flush_recordset()
    records.env.cr.execute(SQL(
        "SELECT id FROM %s WHERE id IN %s ORDER BY id FOR NO KEY UPDATE",
        SQL.identifier(records._table), tuple(records.ids) or (0,)))
    # Under REPEATABLE READ the write forces a native retry of stale snapshots.
    records.env.cr.execute(SQL(
        "UPDATE %s SET %s = %s + 1 WHERE id IN %s",
        SQL.identifier(records._table), SQL.identifier(field), SQL.identifier(field),
        tuple(records.ids) or (0,)))
    records.invalidate_recordset()


class OperationMixin(models.AbstractModel):
    _name = "equipment.operation.mixin"
    _description = "Equipment Company and Security Helpers"
    _check_company_auto = True

    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company, index=True
    )

    def _require_group(self, group):
        allowed = self.env.su or self.env.user.has_group(
            "equipment_operations_management." + group
        )
        if group == "group_manager":
            allowed = allowed or self.env.user.has_group(
                "equipment_operations_management.group_equipment_officer"
            )
        if not allowed:
            raise AccessError(
                _("Your equipment operations role does not permit this action.")
            )
        self.check_access("write")

    def _lock(self):
        _lock_revision(self)



class ResUsers(models.Model):
    _inherit = "res.users"

    equipment_location_ids = fields.Many2many(
        "equipment.operation.location",
        string="Allowed Equipment Locations",
        groups="base.group_system",
        help="Empty means all locations in allowed companies. Managed only by system administrators.",
    )

    def write(self, vals):
        result = super().write(vals)
        if "equipment_location_ids" in vals:
            self.env.registry.clear_cache()
        return result

    equipment_lock_revision = fields.Integer(
        default=0, readonly=True, copy=False, groups="base.group_system"
    )
