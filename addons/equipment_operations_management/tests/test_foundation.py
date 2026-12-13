from datetime import datetime
from psycopg2 import IntegrityError
from odoo.tools import mute_logger
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEquipmentFoundation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(su=True)
        cls.env.user.group_ids = [
            Command.link(
                cls.env.ref("equipment_operations_management.group_manager").id
            )
        ]
        cls.company = cls.env.company
        cls.location = cls.env["equipment.operation.location"].create(
            {"name": "Main Yard", "code": "Y01"}
        )
        cls.category = cls.env["maintenance.equipment.category"].create(
            {"name": "Forklift", "company_id": cls.company.id}
        )
        cls.equipment = cls.env["maintenance.equipment"].create(
            {
                "name": "Forklift 01",
                "operation_code": "FL-001",
                "operation_enabled": True,
                "operation_location_id": cls.location.id,
                "category_id": cls.category.id,
                "company_id": cls.company.id,
            }
        )
        cls.meter = cls.env["equipment.operation.meter"].create(
            {
                "name": "Engine",
                "equipment_id": cls.equipment.id,
                "uom_id": cls.env.ref("uom.product_uom_hour").id,
            }
        )
        cls.requester = cls.env["res.users"].create(
            {
                "name": "Requester",
                "login": "eq-requester",
                "company_id": cls.company.id,
                "company_ids": [Command.set(cls.company.ids)],
                "group_ids": [
                    Command.set(
                        cls.env.ref(
                            "equipment_operations_management.group_requester"
                        ).ids
                    )
                ],
            }
        )

    def test_register_and_controlled_status(self):
        self.assertEqual(self.equipment.operation_state, "available")
        with self.assertRaises(AccessError):
            self.equipment.write({"operation_state": "broken"})
        self.equipment.action_mark_broken()
        self.assertEqual(self.equipment.operation_state, "broken")
        self.equipment.action_mark_available()
        self.assertEqual(self.equipment.operation_state, "available")
        with self.assertRaises(UserError):
            self.equipment.unlink()

    def test_managed_equipment_requires_setup(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["maintenance.equipment"].create(
                {"name": "Incomplete", "operation_enabled": True}
            )

    def test_meter_neighbors_and_immutability(self):
        Reading = self.env["equipment.operation.meter.reading"]
        first = Reading.create(
            {"meter_id": self.meter.id, "date": datetime(2026, 1, 1), "value": 100}
        )
        Reading.create(
            {"meter_id": self.meter.id, "date": datetime(2026, 1, 3), "value": 120}
        )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Reading.create(
                {"meter_id": self.meter.id, "date": datetime(2026, 1, 2), "value": 125}
            )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Reading.create(
                {"meter_id": self.meter.id, "date": datetime(2026, 1, 4), "value": 90}
            )
        with self.assertRaises(AccessError):
            first.write({"value": 50})
        with self.assertRaises(UserError):
            first.unlink()
        self.assertEqual(self.meter.current_value, 120)

    def test_requester_cannot_change_status(self):
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.equipment.with_user(self.requester).action_mark_broken()

    def test_company_and_site_isolation(self):
        other = self.env["res.company"].create({"name": "Other Equipment Company"})
        site = self.env["equipment.operation.location"].create(
            {"name": "Other Yard", "code": "Y02", "company_id": other.id}
        )
        hidden = self.env["maintenance.equipment"].create(
            {
                "name": "Other",
                "company_id": other.id,
                "operation_code": "OTHER",
                "category_id": False,
                "operation_location_id": site.id,
            }
        )
        self.env.invalidate_all()
        self.assertNotIn(
            hidden,
            self.env["maintenance.equipment"].with_user(self.requester).search([]),
        )
        second_site = self.env["equipment.operation.location"].create(
            {"name": "Restricted", "code": "Y03"}
        )
        self.requester.equipment_location_ids = second_site
        self.env.invalidate_all()
        self.assertNotIn(
            self.equipment,
            self.env["maintenance.equipment"].with_user(self.requester).search([]),
        )

    def test_branch_location_scope_includes_descendants_only(self):
        branch = self.env["equipment.operation.location"].create(
            {"name": "Northern Branch", "code": "BR-N", "kind": "branch"}
        )
        self.location.parent_id = branch
        other = self.env["equipment.operation.location"].create(
            {"name": "Unrelated Yard", "code": "BR-X"}
        )
        self.requester.equipment_location_ids = branch
        sites = (
            self.env["equipment.operation.location"]
            .with_user(self.requester)
            .search([])
        )
        self.assertIn(branch, sites)
        self.assertIn(self.location, sites)
        self.assertNotIn(other, sites)
        self.assertIn(
            self.equipment,
            self.env["maintenance.equipment"].with_user(self.requester).search([]),
        )

    def test_reference_codes_reject_case_space_duplicates_and_blanks(self):
        for model, values in [
            ("maintenance.equipment", {"name": "Duplicate", "company_id": self.company.id,
                                      "operation_code": " fl-001 "}),
            ("equipment.operation.location", {"name": "Duplicate", "code": " y01 "}),
        ]:
            with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"), self.cr.savepoint():
                self.env[model].create(values)
        policy = self.env["equipment.operation.status.policy"].create({
            "name": "Identity policy", "code": "READY", "canonical_state": "available"})
        with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"), self.cr.savepoint():
            policy.copy({"code": " ready "})
        for model, values in [
            ("maintenance.equipment", {"name": "Blank", "operation_code": "   "}),
            ("equipment.operation.location", {"name": "Blank", "code": "   "}),
            ("equipment.operation.status.policy", {"name": "Blank", "code": "   ", "canonical_state": "available"}),
        ]:
            with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"), self.cr.savepoint():
                self.env[model].create(values)
        other = self.env["res.company"].create({"name": "Independent identity company"})
        self.env["equipment.operation.location"].create({"name": "Other yard", "code": "y01", "company_id": other.id})
        # Native Maintenance equipment without an operations code remains valid.
        self.env["maintenance.equipment"].create({"name": "Native equipment without code"})

    def test_legacy_identity_preflight_reports_without_merging(self):
        from odoo.addons.equipment_operations_management.tools.reference_integrity import reference_collisions
        self.assertFalse(reference_collisions(self.cr))
        # Simulate the former case-sensitive schema inside a rolled-back savepoint.
        with self.assertRaisesRegex(RuntimeError, "restore fixture schema"), self.cr.savepoint():
            self.cr.execute("DROP INDEX maintenance_equipment_code_unique")
            duplicate = self.env["maintenance.equipment"].create({
                "name": "Legacy code variant", "operation_code": " fl-001 ", "company_id": self.company.id})
            issues = reference_collisions(self.cr)
            issue = next(i for i in issues if i['model'] == 'maintenance.equipment')
            self.assertEqual(set(issue['ids']), {self.equipment.id, duplicate.id})
            self.assertTrue(duplicate.exists())
            raise RuntimeError("restore fixture schema")
