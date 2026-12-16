from datetime import timedelta
from freezegun import freeze_time
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from .test_dispatch import TestEquipmentDispatch


@tagged("post_install", "-at_install")
class TestEquipmentExecution(TestEquipmentDispatch):
    def _running_order_log(self):
        order = self._order()
        assignment = self._assign(order)
        order.action_schedule()
        order.action_start()
        self.env.invalidate_all()
        log = (
            self.env["equipment.operation.log"]
            .with_user(self.operator)
            .create({"assignment_id": assignment.id})
        )
        return order, log

    def test_operator_timers_approval_and_order_completion(self):
        order, log = self._running_order_log()
        with freeze_time(self.start):
            log.action_start()
            self.equipment.invalidate_recordset()
            self.assertEqual(self.equipment.current_operation_operator_id, self.operator)
            self.assertEqual(self.equipment.active_operation_order_id, order)
        with freeze_time(self.start + timedelta(hours=1)):
            log.action_pause()
        with freeze_time(self.start + timedelta(hours=1, minutes=30)):
            log.action_resume()
        with freeze_time(self.start + timedelta(hours=2)):
            log.write({"completed_quantity": 30})
            log.action_finish()
            log.action_submit()
        self.assertAlmostEqual(log.productive_hours, 1.5)
        self.assertAlmostEqual(log.waiting_hours, 0.5)
        self.assertAlmostEqual(log.elapsed_hours, 2)
        self.assertAlmostEqual(log.productivity, 20)
        self.assertEqual(order.completed_quantity, 0)
        log.with_user(self.env.user).action_approve()
        self.assertEqual(order.completed_quantity, 30)
        order.action_complete()
        self.assertEqual(order.state, "completed")
        self.assertEqual(order.request_id.state, "completed")
        self.assertEqual(log.assignment_id.state, "completed")
        with self.assertRaises(UserError):
            log.with_user(self.env.user).write({"completed_quantity": 999})
        with self.assertRaises(AccessError):
            log.segment_ids.write({"end": self.end})

    def test_meter_and_downtime(self):
        order, log = self._running_order_log()
        log.write({"meter_id": self.meter.id, "start_value": 100})
        with freeze_time(self.start):
            log.action_start()
        with freeze_time(self.start + timedelta(hours=1)):
            log.downtime_reason = "technical"
            log.action_record_downtime()
        with freeze_time(self.start + timedelta(hours=2)):
            log.end_value = 101
            log.action_finish()
        self.assertEqual(log.downtime_hours, 1)
        self.assertEqual(log.productive_hours, 1)
        readings = self.env["equipment.operation.meter.reading"].search(
            [("operation_log_id", "=", log.id)]
        )
        self.assertEqual(len(readings), 2)
        self.assertEqual(self.meter.current_value, 101)

    def test_actual_overlap_and_unauthorized_start(self):
        order, first = self._running_order_log()
        second = (
            self.env["equipment.operation.log"]
            .with_user(self.operator)
            .create({"assignment_id": first.assignment_id.id})
        )
        with freeze_time(self.start):
            first.action_start()
        with freeze_time(self.start + timedelta(minutes=10)):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                second.action_start()
        with self.assertRaises(UserError):
            order.action_complete()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env["equipment.operation.time.segment"].create(
                {"log_id": first.id, "start": self.start, "kind": "productive"}
            )

    def test_protect_execution_evidence(self):
        order, log = self._running_order_log()
        with self.assertRaises(AccessError):
            log.write({"actual_start": self.start})
        with self.assertRaises(AccessError):
            log.write({"state": "approved"})
        with self.assertRaises(UserError), freeze_time(self.start - timedelta(hours=1)):
            log.action_start()

    def test_daily_print_distinguishes_missing_and_zero_meter_evidence(self):
        order, log = self._running_order_log()
        service = self.env['report.equipment_operations_management.daily_log'].with_context(lang='en_US')
        def printed():
            document = service._get_report_values(log.ids)['print_documents'][0]
            return dict(zip(service._report_fields, [value for label, value in document['cells']]))
        self.assertEqual(printed()['start_value'], '—')
        self.assertEqual(printed()['end_value'], '—')
        meter = self.env['equipment.operation.meter'].create({'name': 'Measured engine hours',
            'equipment_id': self.equipment.id, 'uom_id': self.env.ref('uom.product_uom_hour').id})
        log.write({'meter_id': meter.id})
        self.assertEqual(printed()['start_value'], '—')
        with freeze_time(self.start):
            log.action_start()
        self.assertEqual(printed()['start_value'], '0.000')
        self.assertEqual(printed()['end_value'], '—')
        with freeze_time(self.start + timedelta(hours=1, minutes=7, seconds=30)):
            log.write({'end_value': 1.125})
            log.action_finish()
        self.assertEqual(printed()['end_value'], '1.125')
