from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.addons.equipment_operations_management.tests.test_dispatch import (
    TestEquipmentDispatch,
)


@tagged("post_install", "-at_install")
class TestEquipmentFuel(TestEquipmentDispatch):
    def test_fuel_numbering_and_equipment_meter_evidence(self):
        request = self._fuel_request()
        self.assertNotEqual(request.name, 'New')
        self.assertEqual(request._fields['name'].string, 'Request Number')
        with self.assertRaises(AccessError):
            request.write({'name': 'MANUAL-FUEL-NUMBER'})
        other = self.env['maintenance.equipment'].create({
            'name': 'Other Fuel Asset', 'operation_code': 'OTHER-FUEL-ASSET',
            'operation_enabled': True, 'operation_location_id': self.location.id,
            'category_id': self.category.id})
        meter = self.env['equipment.operation.meter'].create({
            'name': 'Other Engine', 'equipment_id': other.id,
            'uom_id': self.env.ref('uom.product_uom_hour').id})
        wrong = self.env['equipment.operation.meter.reading'].create({'meter_id': meter.id, 'value': 10})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            request.write({'meter_reading_id': wrong.id})
        correct = self.env['equipment.operation.meter.reading'].create({'meter_id': self.meter.id, 'value': 10})
        request.meter_reading_id = correct
        self.assertEqual(request.meter_reading_id.equipment_id, request.equipment_id)
        order = request.order_id
        order.action_schedule()
        assignment = order.assignment_ids[:1]
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['equipment.operation.log'].create({'assignment_id': assignment.id, 'meter_id': meter.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['equipment.operation.log'].create({'assignment_id': assignment.id, 'equipment_id': other.id})

    def test_native_spare_transfer_retains_maintenance_reference(self):
        from odoo import Command

        job = self.env["maintenance.request"].create(
            {"name": "Hydraulic repair", "equipment_id": self.equipment.id}
        )
        picking = self.env["stock.picking"].create(
            {
                "equipment_maintenance_request_id": job.id,
                "picking_type_id": self.warehouse.int_type_id.id,
                "location_id": self.warehouse.lot_stock_id.id,
                "location_dest_id": self.tank.id,
                "move_ids": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": 2,
                            "product_uom": self.product.uom_id.id,
                            "location_id": self.warehouse.lot_stock_id.id,
                            "location_dest_id": self.tank.id,
                        }
                    )
                ],
            }
        )
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.warehouse.lot_stock_id, 10
        )
        picking.action_confirm()
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        picking.move_ids._action_done()
        self.assertEqual(picking.state, "done")
        self.assertIn(picking, job.equipment_spare_picking_ids)
        action = job.action_open_equipment_spares()
        self.assertIn(picking, self.env[action["res_model"]].search(action["domain"]))

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {
                "name": "Diesel",
                "type": "consu",
                "is_storable": True,
                "uom_id": cls.env.ref("uom.product_uom_litre").id,
            }
        )
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.company.id)], limit=1
        )
        cls.tank = cls.env["stock.location"].create(
            {
                "name": "Equipment Fuel Tank",
                "usage": "internal",
                "company_id": cls.company.id,
            }
        )

    def _fuel_request(self):
        order = self._order()
        self._assign(order)
        return self.env["equipment.operation.fuel.request"].create(
            {
                "order_id": order.id,
                "equipment_id": self.equipment.id,
                "location_id": self.location.id,
                "product_id": self.product.id,
                "quantity": 20,
                "requester_id": self.requester.id,
                "picking_type_id": self.warehouse.int_type_id.id,
                "source_location_id": self.warehouse.lot_stock_id.id,
                "destination_location_id": self.tank.id,
            }
        )

    def test_inventory_handling_uses_native_transfer_reference(self):
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.warehouse.int_type_id.id,
                "location_id": self.warehouse.lot_stock_id.id,
                "location_dest_id": self.tank.id,
            }
        )
        request = self._request()
        request.stock_picking_id = picking
        action = picking.action_equipment_operation_requests()
        self.assertIn(request, self.env[action["res_model"]].search(action["domain"]))
        self.assertEqual(action["context"]["default_stock_picking_id"], picking.id)
        self.assertFalse(picking.move_ids)

    def test_approved_fuel_issue_is_idempotent(self):
        request = self._fuel_request()
        with self.assertRaises(UserError):
            request.action_create_transfer()
        request.action_submit()
        request.action_approve()
        first = request.action_create_transfer()
        second = request.action_create_transfer()
        self.assertEqual(first["res_id"], second["res_id"])
        self.assertEqual(request.issued_quantity, 0)
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.warehouse.lot_stock_id, 100
        )
        move = request.picking_id.move_ids
        move._action_assign()
        move.quantity = 20
        move.picked = True
        move._action_done()
        self.assertEqual(request.issued_quantity, 20)
        self.assertEqual(move.location_dest_id, self.tank)
        self.assertFalse(self.env["equipment.operation.fuel.log"].search([]))
        with self.assertRaises(AccessError):
            request.write({"picking_id": False})

    def test_fuel_requires_operational_reference(self):
        request = self._fuel_request()
        other = self.equipment.copy(
            {"operation_code": "UNASSIGNED", "serial_no": False}
        )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            request.equipment_id = other

    def _complete_fuel_issue(self):
        request = self._fuel_request()
        request.action_submit()
        request.action_approve()
        request.action_create_transfer()
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.warehouse.lot_stock_id, 100
        )
        move = request.picking_id.move_ids
        move._action_assign()
        move.quantity = 20
        move.picked = True
        move._action_done()
        return request

    def _return_picking(self, picking, quantity):
        wizard = (
            self.env["stock.return.picking"]
            .with_context(active_model="stock.picking", active_id=picking.id)
            .create({"picking_id": picking.id})
        )
        wizard.product_return_moves.quantity = quantity
        return wizard._create_return()

    def test_native_fuel_return_and_return_of_return_reconcile_net_issue(self):
        request = self._complete_fuel_issue()
        returned = self._return_picking(request.picking_id, 6)
        returned.move_ids.quantity = 6
        returned.move_ids.picked = True
        returned.move_ids._action_done()
        self.assertEqual(request.issued_quantity, 20)
        self.assertEqual(request.returned_quantity, 6)
        self.assertEqual(request.net_issued_quantity, 14)
        redelivered = self._return_picking(returned, 3)
        redelivered.move_ids.quantity = 3
        redelivered.move_ids.picked = True
        redelivered.move_ids._action_done()
        self.assertEqual(request.issued_quantity, 23)
        self.assertEqual(request.returned_quantity, 6)
        self.assertEqual(request.net_issued_quantity, 17)
        self.assertFalse(self.env["equipment.operation.fuel.log"].search([]))

    def test_native_fuel_overreturn_and_lineage_injection_rejected(self):
        request = self._complete_fuel_issue()
        returned = self._return_picking(request.picking_id, 21)
        returned.move_ids.quantity = 21
        returned.move_ids.picked = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            returned.move_ids._action_done()
        self.assertEqual(request.net_issued_quantity, 20)
        with self.assertRaises(AccessError):
            request.picking_id.move_ids.write({"equipment_fuel_request_id": False})
        with self.assertRaises(AccessError):
            returned.move_ids.write({"equipment_fuel_direction": 1})

    def test_fuel_backorder_retains_one_authorization_and_quantity_cap(self):
        request = self._fuel_request()
        request.action_submit()
        request.action_approve()
        request.action_create_transfer()
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.warehouse.lot_stock_id, 100
        )
        move = request.picking_id.move_ids
        move._action_assign()
        move.quantity = 12
        move.picked = True
        move._action_done()
        self.assertEqual(request.issued_quantity, 12)
        backorder = request.picking_id.backorder_ids
        self.assertEqual(len(backorder), 1)
        self.assertEqual(backorder.move_ids.equipment_fuel_request_id, request)
        backorder.move_ids.quantity = 8
        backorder.move_ids.picked = True
        backorder.move_ids._action_done()
        self.assertEqual(request.net_issued_quantity, 20)

    def test_fuel_workspace_uses_real_approval_and_completed_stock_evidence(self):
        from odoo import fields
        dashboard = self.env['equipment.operation.dashboard'].create({'company_id': self.company.id,
            'equipment_id': self.equipment.id, 'date_from': fields.Date.today(),
            'date_to': fields.Date.today(), 'perspective': 'fuel'})
        request = self._fuel_request()
        request.action_submit()
        self.assertEqual(dashboard.fuel_workspace['cards'][0]['value'], 1)
        action = dashboard.action_open_fuel_queue('submitted')
        self.assertIn(request, self.env[action['res_model']].search(action['domain']))
        request.action_approve()
        request.action_create_transfer()
        self.env['stock.quant']._update_available_quantity(self.product, self.warehouse.lot_stock_id, 100)
        move = request.picking_id.move_ids
        move._action_assign()
        move.quantity = 20
        move.picked = True
        move._action_done()
        dashboard.invalidate_recordset()
        self.assertEqual(dashboard.fuel_workspace['cards'][2]['value'], 1)
        self.assertEqual(dashboard.fuel_workspace['issue_rows'][0]['issued'], 20)
        self.assertEqual(dashboard.fuel_workspace['issue_rows'][0]['net'], 20)
        from odoo import Command
        other_site = self.env['equipment.operation.location'].create({'name': 'Restricted fuel site', 'code': 'FUEL16-RESTRICTED'})
        other_user = self.env['res.users'].create({'name': 'Restricted stock reader', 'login': 'fuel16-restricted-reader',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'equipment_location_ids': [Command.set(other_site.ids)],
            'group_ids': [Command.set((self.env.ref('equipment_operations_management.group_requester') |
                                       self.env.ref('stock.group_stock_user')).ids)]})
        self.assertEqual(self.env['stock.move'].with_user(other_user).search_count([('id', '=', move.id)]), 1)
        restricted = self.env['equipment.operation.dashboard'].with_user(other_user).create({
            'company_id': self.company.id, 'date_from': fields.Date.today(),
            'date_to': fields.Date.today(), 'perspective': 'fuel'})
        self.assertEqual(restricted.fuel_workspace['cards'][2]['value'], 0)
        dashboard.operator_id = self.operator
        self.assertIsNone(dashboard.fuel_workspace['cards'][2]['value'])
        with self.assertRaises(UserError):
            dashboard.action_open_fuel_queue('issues')
