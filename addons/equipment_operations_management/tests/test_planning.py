from datetime import timedelta
from freezegun import freeze_time
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from .test_execution import TestEquipmentExecution


@tagged("post_install", "-at_install")
class TestEquipmentPlanning(TestEquipmentExecution):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.second_manager = cls.env["res.users"].create(
            {
                "name": "Second Independent Manager",
                "login": "eq-planning-manager",
                "company_id": cls.company.id,
                "company_ids": [Command.set(cls.company.ids)],
                "group_ids": [
                    Command.set(
                        cls.env.ref("equipment_operations_management.group_manager").ids
                    )
                ],
            }
        )

    def test_multicategory_request_keeps_units_and_approved_scope(self):
        category = self.env["maintenance.equipment.category"].create(
            {"name": "Crane", "company_id": self.company.id}
        )
        request = self._request()
        self.env["equipment.operation.request.line"].create(
            [
                {
                    "request_id": request.id,
                    "category_id": self.category.id,
                    "target_quantity": 30,
                    "uom_id": self.env.ref("uom.product_uom_unit").id,
                },
                {
                    "request_id": request.id,
                    "category_id": category.id,
                    "target_quantity": 10,
                    "uom_id": self.env.ref("uom.product_uom_ton").id,
                },
            ]
        )
        request.action_submit()
        with self.assertRaises(UserError):
            request.line_ids[0].write({"target_quantity": 999})
        request.action_approve()
        request.action_create_order()
        self.assertEqual(len(request.order_ids), 2)
        crane_order = request.order_ids.filtered(
            lambda order: order.operation_category_id == category
        )
        self.assertEqual(
            crane_order.operation_uom_id, self.env.ref("uom.product_uom_ton")
        )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(crane_order)
        with self.assertRaises(AccessError):
            crane_order.write({"operation_category_id": self.category.id})
        self.assertFalse(request._is_target_completed())

    def test_sequential_approval_snapshot_and_distinct_reviewers(self):
        Rule = self.env["equipment.operation.approval.rule"]
        Rule.create(
            [
                {
                    "name": "Site review",
                    "sequence": 10,
                    "group_id": self.env.ref(
                        "equipment_operations_management.group_supervisor"
                    ).id,
                },
                {
                    "name": "Operations review",
                    "sequence": 20,
                    "minimum_hours": 3,
                    "group_id": self.env.ref(
                        "equipment_operations_management.group_manager"
                    ).id,
                },
            ]
        )
        request = self._request()
        request.action_submit()
        self.assertEqual(len(request.approval_ids), 2)
        # Later configuration changes must not rewrite the submitted approval snapshot.
        Rule.search([]).write({"active": False})
        request.action_approve()
        self.assertEqual(request.state, "submitted")
        with self.assertRaises(UserError):
            request.action_approve()
        request.with_user(self.second_manager).action_approve()
        self.assertEqual(request.state, "approved")
        self.assertEqual(len(request.approval_ids.approver_id), 2)
        with self.assertRaises(AccessError):
            request.approval_ids.write({"state": "pending"})

    def test_my_approval_inbox_follows_next_tier_and_excludes_prior_reviewer(self):
        self.env['equipment.operation.approval.rule'].create([
            {'name': 'First', 'group_id': self.env.ref('equipment_operations_management.group_manager').id},
            {'name': 'Second', 'sequence': 20, 'group_id': self.env.ref('equipment_operations_management.group_manager').id}])
        request = self._request()
        request.action_submit()
        mine = self.env['equipment.operation.request']
        self.assertIn(request, mine.search([('can_approve', '=', True)]))
        self.assertTrue(request.can_approve)
        request.action_approve()
        self.assertFalse(request.can_approve)
        self.assertNotIn(request, mine.search([('can_approve', '=', True)]))
        self.assertIn(request, mine.search([('can_approve', '=', False)]))
        self.assertIn(request, mine.search([('can_approve', '!=', True)]))
        second = request.with_user(self.second_manager)
        self.assertTrue(second.can_approve)
        self.assertIn(second, mine.with_user(self.second_manager).search([('can_approve', '=', True)]))
        second.action_approve()
        self.assertNotIn(second, mine.with_user(self.second_manager).search([('can_approve', '=', True)]))

    def test_my_approval_inbox_respects_company_site_and_requester(self):
        request = self._request()
        request.action_submit()
        approver = self.second_manager
        self.assertIn(request, self.env['equipment.operation.request'].with_user(approver).search([('can_approve', '=', True)]))
        self.assertNotIn(request, self.env['equipment.operation.request'].with_user(self.requester).search([('can_approve', '=', True)]))
        hidden = self.env['equipment.operation.location'].create({'name': 'Restricted Yard', 'code': 'APPR-HIDDEN'})
        approver.equipment_location_ids = [Command.set(hidden.ids)]
        self.assertNotIn(request, self.env['equipment.operation.request'].with_user(approver).search([('can_approve', '=', True)]))
        with self.assertRaises(AccessError):
            request.with_user(approver).action_approve()

    def test_resubmission_starts_new_inbox_cycle_and_routing_is_protected(self):
        self.env['equipment.operation.approval.rule'].create([
            {'name': 'First', 'group_id': self.env.ref('equipment_operations_management.group_manager').id},
            {'name': 'Second', 'sequence': 20, 'group_id': self.env.ref('equipment_operations_management.group_manager').id}])
        request = self._request()
        request.action_submit()
        request.action_approve()
        request.decision_reason = "   "
        for action in (request.action_cancel, request.action_reject, request.action_return_to_draft):
            with self.assertRaises(ValidationError):
                action()
        request.decision_reason = "Revise target"
        request.action_return_to_draft()
        self.assertEqual(len(request.approval_ids.filtered(lambda step: step.state == 'void')), 1)
        request.action_submit()
        self.assertFalse(request.decision_reason)
        self.assertTrue(request.can_approve)
        self.assertFalse(request.current_reviewer_ids)
        with self.assertRaises(AccessError):
            request.write({'pending_approval_group_id': False})
        with self.assertRaises(AccessError):
            request.write({'current_reviewer_ids': [Command.clear()]})
        request.action_approve()
        request.with_user(self.second_manager).action_approve()
        self.assertEqual(request.state, 'approved')
        self.second_manager.active = False
        self.assertEqual(len(request.current_reviewer_ids), 2)

    def test_roster_coverage_conflict_and_reserved_shift_cancellation(self):
        self.operation_type.roster_required = True
        order = self._order()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(order)
        shift = (
            self.env["equipment.operation.operator.shift"]
            .with_user(self.second_manager)
            .create(
                {
                    "operator_id": self.operator.id,
                    "location_id": self.location.id,
                    "start": self.start,
                    "end": self.end,
                }
            )
        )
        with self.assertRaises(UserError):
            shift.action_approve()
        shift.with_user(self.env.user).action_approve()
        self._assign(order)
        with self.assertRaises(UserError):
            shift.with_user(self.env.user).action_cancel()
        overlapping = (
            self.env["equipment.operation.operator.shift"]
            .with_user(self.second_manager)
            .create(
                {
                    "operator_id": self.operator.id,
                    "location_id": self.location.id,
                    "start": self.start + timedelta(hours=1),
                    "end": self.end + timedelta(hours=1),
                }
            )
        )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            overlapping.with_user(self.env.user).action_approve()

    def test_meter_correction_preserves_raw_evidence_and_neighbor_bounds(self):
        Reading = self.env["equipment.operation.meter.reading"]
        Reading.create({"meter_id": self.meter.id, "date": self.start, "value": 100})
        last = Reading.create(
            {"meter_id": self.meter.id, "date": self.end, "value": 120}
        )
        correction = self.env["equipment.operation.meter.correction"].create(
            {
                "reading_id": last.id,
                "corrected_value": 118,
                "reason": "Independent calibrated meter verification",
            }
        )
        correction.action_submit()
        with self.assertRaises(UserError):
            correction.action_approve()
        correction.with_user(self.second_manager).action_approve()
        self.assertEqual(last.value, 120)
        self.assertEqual(last.effective_value, 118)
        self.assertEqual(self.meter.current_value, 118)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Reading.create(
                {
                    "meter_id": self.meter.id,
                    "date": self.end + timedelta(hours=1),
                    "value": 117,
                }
            )
        with self.assertRaises(AccessError):
            correction.write({"approval_key": False})

    def test_nonproductive_timer_remains_operating_not_waiting(self):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.start + timedelta(hours=1)):
            log.action_nonproductive()
        with freeze_time(self.start + timedelta(hours=1, minutes=30)):
            log.action_resume()
        with freeze_time(self.start + timedelta(hours=2)):
            log.completed_quantity = 30
            log.action_finish()
        self.assertEqual(log.productive_hours, 1.5)
        self.assertEqual(log.nonproductive_hours, 0.5)
        self.assertEqual(log.operating_hours, 2)
        self.assertEqual(log.waiting_hours, 0)
        self.assertEqual(log.productivity, 20)

    def test_recommendation_excludes_reserved_and_open_maintenance(self):
        order = self._order()
        action = order.action_suggest_equipment()
        self.assertIn(
            self.equipment,
            self.env[action["res_model"]].search(action["domain"]).equipment_id,
        )
        self._assign(order)
        second = self._order()
        action = second.action_suggest_equipment()
        self.assertNotIn(
            self.equipment,
            self.env[action["res_model"]].search(action["domain"]).equipment_id,
        )

        order.action_cancel()
        self.env["maintenance.request"].create(
            {
                "name": "Open hydraulic repair",
                "equipment_id": self.equipment.id,
                "maintenance_type": "corrective",
            }
        )
        action = second.action_suggest_equipment()
        self.assertNotIn(
            self.equipment,
            self.env[action["res_model"]].search(action["domain"]).equipment_id,
        )

    def test_ranked_suggestions_apply_capacity_and_cost_preference(self):
        order = self._order()
        self.equipment.write(
            {
                "operating_capacity": 10,
                "dispatch_hour_cost": 100,
                "dispatch_cost_known": True,
            }
        )
        cheaper = self.equipment.copy(
            {
                "operation_code": "CHEAPER",
                "serial_no": False,
                "operating_capacity": 12,
                "dispatch_hour_cost": 50,
            }
        )
        order.write(
            {"required_operating_capacity": 9, "dispatch_preference": "capacity"}
        )
        action = order.action_suggest_equipment()
        self.assertEqual(
            self.env[action["res_model"]].search(action["domain"])[0].equipment_id,
            self.equipment,
        )
        order.dispatch_preference = "cost"
        action = order.action_suggest_equipment()
        self.assertEqual(
            self.env[action["res_model"]].search(action["domain"])[0].equipment_id,
            cheaper,
        )
        order.required_operating_capacity = 13
        action = order.action_suggest_equipment()
        self.assertFalse(self.env[action["res_model"]].search(action["domain"]))

    def test_approved_request_quantity_caps_peak_assignments_across_orders(self):
        request = self._request()
        request.action_submit()
        request.action_approve()
        first = self.env["equipment.operation.order"].browse(
            request.action_create_order()["res_id"]
        )
        self._assign(first, planned_end=self.start + timedelta(hours=2))
        second = self.env["equipment.operation.order"].browse(
            request.action_create_order()["res_id"]
        )
        other = self.equipment.copy(
            {"operation_code": "LIMIT-OTHER", "serial_no": False}
        )
        self.env["equipment.operation.operator.qualification"].create(
            {
                "operator_id": self.second_manager.id,
                "category_id": self.category.id,
                "certificate": "Second resource qualification",
                "valid_from": "2026-01-01",
                "valid_until": "2028-12-31",
            }
        )
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._assign(
                second,
                equipment_id=other.id,
                operator_id=self.second_manager.id,
                planned_start=self.start + timedelta(hours=1),
            )
        self._assign(
            second,
            equipment_id=other.id,
            operator_id=self.second_manager.id,
            planned_start=self.start + timedelta(hours=2),
        )

    def test_actual_overtime_is_retained_but_requires_independent_authorization(self):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.end + timedelta(hours=1)):
            log.action_finish()
        self.assertEqual(log.overtime_hours, 1)
        with self.assertRaises(UserError):
            log.action_submit()
        exception = (
            self.env["equipment.operation.execution.exception"]
            .with_user(self.operator)
            .create(
                {
                    "log_id": log.id,
                    "reason": "Customer clearance delayed equipment release",
                }
            )
        )
        exception.action_submit()
        with self.assertRaises(AccessError):
            exception.action_approve()
        exception.with_user(self.env.user).action_approve()
        log.action_submit()
        log.with_user(self.env.user).action_approve()
        self.assertEqual(log.operating_hours, 5)
        with self.assertRaises(AccessError):
            log.write({"overtime_hours": 0})

    def test_meter_replacement_is_independent_and_preserves_raw_counter_history(self):
        self.equipment.primary_operation_meter_id = self.meter
        self.env["equipment.operation.meter.reading"].create(
            {"meter_id": self.meter.id, "date": self.start, "value": 80}
        )
        replacement = self.env["equipment.operation.meter.replacement"].create(
            {
                "meter_id": self.meter.id,
                "new_meter_name": "Replacement engine meter",
                "closing_value": 80,
                "initial_value": 10,
                "reason": "Certified counter hardware replacement",
            }
        )
        replacement.action_submit()
        with self.assertRaises(UserError):
            replacement.action_approve()
        with freeze_time(self.start + timedelta(hours=1)):
            replacement.with_user(self.second_manager).action_approve()
        self.assertFalse(self.meter.active)
        self.assertEqual(self.meter.current_value, 80)
        self.assertEqual(replacement.new_meter_id.current_value, 10)
        self.assertEqual(replacement.new_meter_id.replaces_id, self.meter)
        self.assertEqual(
            self.equipment.primary_operation_meter_id, replacement.new_meter_id
        )
        with self.assertRaises(AccessError):
            self.env["equipment.operation.meter"].create(
                {
                    "name": "Unapproved swap",
                    "equipment_id": self.equipment.id,
                    "uom_id": self.meter.uom_id.id,
                    "replaces_id": replacement.new_meter_id.id,
                    "replacement_reason": "Attempt to bypass approval",
                }
            )

    def test_equipment_qr_report_renders_native_barcode_with_record_access(self):
        action = self.env.ref(
            "equipment_operations_management.action_report_equipment_identity"
        )
        html, kind = action._render_qweb_html(action.report_name, self.equipment.ids)
        self.assertEqual(kind, "html")
        self.assertIn(b"data:image/png;base64,", html)
        self.assertIn(self.equipment.operation_code.encode(), html)
        self.assertIn(str(self.equipment.id), self.equipment.operation_qr_url)
        order = self._order()
        self._assign(order)
        report = self.env.ref(
            "equipment_operations_management.action_report_work_order"
        )
        work_html, kind = report._render_qweb_html(report.report_name, order.ids)
        self.assertEqual(kind, "html")
        self.assertIn(order.name.encode(), work_html)
        self.assertIn(self.equipment.name.encode(), work_html)
        hidden = self.env["res.company"].create({"name": "Foreign report company"})
        hidden_equipment = self.env["maintenance.equipment"].create(
            {"name": "Foreign report asset", "company_id": hidden.id}
        )
        with self.assertRaises(AccessError):
            self.env[
                "report.equipment_operations_management.equipment_identity"
            ].with_user(self.requester)._get_report_values(hidden_equipment.ids)

    def test_repeated_order_preparation_reuses_draft_and_allows_later_orders(self):
        request = self._request()
        request.action_submit()
        request.action_approve()
        first = request.action_create_order()['res_id']
        self.assertEqual(request.action_create_order()['res_id'], first)
        self.assertEqual(len(request.order_ids), 1)
        order = self.env['equipment.operation.order'].browse(first)
        self._assign(order)
        order.action_schedule()
        second = request.action_create_order()['res_id']
        self.assertNotEqual(first, second)
        self.assertEqual(request.action_create_order()['res_id'], second)
        # Multiple orders remain valid business records; the factory reuses drafts.
        self.assertEqual(len(request.order_ids), 2)

    def test_multiline_order_preparation_reuses_only_each_missing_line(self):
        request = self._request()
        Line = self.env['equipment.operation.request.line']
        Line.create([{'request_id': request.id, 'category_id': self.category.id,
                      'equipment_count': 1, 'uom_id': request.uom_id.id} for _ in range(2)])
        request.action_submit()
        request.action_approve()
        first = request.action_create_order()
        ids = set(request.order_ids.ids)
        self.assertEqual(len(ids), 2)
        self.assertEqual(first, request.action_create_order())
        cancelled = request.order_ids[0]
        cancelled.action_cancel()
        request.action_create_order()
        self.assertEqual(len(request.order_ids), 3)
        self.assertEqual(len(request.order_ids.filtered(lambda o: o.state == 'draft')), 2)
