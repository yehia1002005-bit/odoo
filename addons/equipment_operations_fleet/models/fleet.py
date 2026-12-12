from odoo import fields, models


class Equipment(models.Model):
    _inherit = "maintenance.equipment"

    operation_vehicle_id = fields.Many2one(
        "fleet.vehicle",
        check_company=True,
        ondelete="restrict",
        string="Native Fleet Vehicle",
        groups="fleet.fleet_group_user",
    )
    operation_vehicle_odometer = fields.Float(
        related="operation_vehicle_id.odometer",
        string="Native Vehicle Odometer",
        groups="fleet.fleet_group_user",
    )
    operation_vehicle_odometer_unit = fields.Selection(
        related="operation_vehicle_id.odometer_unit", groups="fleet.fleet_group_user"
    )
    _operation_vehicle_unique = models.Constraint(
        "UNIQUE(operation_vehicle_id)",
        "This fleet vehicle is already linked to an equipment record.",
    )


class FleetVehicle(models.Model):
    _inherit = "fleet.vehicle"

    operation_equipment_ids = fields.One2many(
        "maintenance.equipment", "operation_vehicle_id", string="Operations Equipment"
    )
