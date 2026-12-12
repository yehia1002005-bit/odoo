from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestServiceAgreement(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.site = cls.env['equipment.operation.location'].create({'name': 'Contracts', 'code': 'CON15'})
        cls.category = cls.env['maintenance.equipment.category'].create({'name': 'Contract category'})
        cls.asset = cls.env['maintenance.equipment'].create({'name': 'Covered asset', 'operation_enabled': True,
            'operation_code': 'CON15', 'operation_location_id': cls.site.id, 'category_id': cls.category.id})
        cls.supplier = cls.env['res.partner'].create({'name': 'Service contractor'})
        cls.manager = cls.env['res.users'].create({'name': 'Agreement manager', 'login': 'agreement-manager15',
            'group_ids': [Command.set(cls.env.ref('equipment_operations_management.group_manager').ids)]})
        cls.today = fields.Date.today()

    def agreement(self, **extra):
        vals = {'equipment_id': self.asset.id, 'location_id': self.site.id,
            'supplier_id': self.supplier.id, 'contract_reference': 'CONTRACT15',
            'date_start': self.today - timedelta(days=5), 'date_end': self.today + timedelta(days=5),
            'terms': 'Parts and labor', 'kind': 'warranty'}
        vals.update(extra)
        return self.env['equipment.operation.service.agreement'].create(vals)

    def test_approval_freeze_native_link_and_close(self):
        agreement = self.agreement()
        with self.assertRaises(UserError):
            agreement.action_activate()
        agreement.with_user(self.manager).action_activate()
        self.assertEqual(agreement.coverage_status, 'covered')
        with self.assertRaises(UserError):
            agreement.write({'coverage_limit': 999})
        request = self.env['maintenance.request'].create({'name': 'Covered repair', 'equipment_id': self.asset.id,
            'equipment_service_agreement_id': agreement.id, 'request_date': self.today})
        self.assertEqual(request.equipment_service_agreement_id, agreement)
        next_job = request.copy({'name': 'Next maintenance interval', 'request_date': self.today + timedelta(days=30)})
        self.assertFalse(next_job.equipment_service_agreement_id)
        agreement.with_user(self.manager).action_close('Replaced by renewed contract')
        self.assertEqual(request.equipment_service_agreement_id, agreement)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['maintenance.request'].create({'name': 'Late association', 'equipment_id': self.asset.id,
                'equipment_service_agreement_id': agreement.id})
        with self.assertRaises(UserError):
            agreement.unlink()

    def test_expired_wrong_equipment_and_reminder_idempotence(self):
        agreement = self.agreement()
        agreement.with_user(self.manager).action_activate()
        agreement._cron_agreement_renewals()
        agreement._cron_agreement_renewals()
        self.assertEqual(len(agreement.activity_ids), 1)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['maintenance.request'].create({'name': 'Outside contract date', 'equipment_id': self.asset.id,
                'equipment_service_agreement_id': agreement.id,
                'request_date': self.today + timedelta(days=30)})
        other = self.env['maintenance.equipment'].create({'name': 'Uncovered asset'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['maintenance.request'].create({'name': 'Wrong asset', 'equipment_id': other.id,
                'equipment_service_agreement_id': agreement.id})

    def test_requester_cannot_read_contract_or_forge_approval(self):
        agreement = self.agreement()
        requester = self.env['res.users'].create({'name': 'Contract requester', 'login': 'contract-requester15',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_requester').ids)]})
        with self.assertRaises(AccessError):
            agreement.with_user(requester).read(['terms'])
        with self.assertRaises(AccessError):
            agreement.write({'approved_by_id': self.manager.id})

    def test_defaults_cannot_forge_approval_or_closed_association(self):
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['equipment.operation.service.agreement'].with_context(
                default_approved_by_id=self.manager.id).create({'location_id': self.site.id,
                'equipment_id': self.asset.id, 'supplier_id': self.supplier.id,
                'contract_reference': 'FORGED', 'date_start': self.today, 'date_end': self.today,
                'terms': 'Forged approval'})
        agreement = self.agreement()
        agreement.with_user(self.manager).action_activate()
        agreement.with_user(self.manager).action_close('No new jobs')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['maintenance.request'].with_context(
                default_equipment_service_agreement_id=agreement.id).create({'name': 'Default bypass',
                'equipment_id': self.asset.id})

    def test_renewal_lineage_and_coverage_period(self):
        agreement = self.agreement()
        agreement.with_user(self.manager).action_activate()
        context = agreement.with_user(self.manager).action_renew()['context']
        self.assertEqual(context['default_renewed_from_id'], agreement.id)
        renewed = self.env['equipment.operation.service.agreement'].with_context(**context).create({
            'contract_reference': 'CONTRACT15-R', 'date_start': agreement.date_end + timedelta(days=1),
            'date_end': agreement.date_end + timedelta(days=366)})
        self.assertEqual(renewed.renewed_from_id, agreement)
        self.assertEqual(renewed.state, 'draft')
        with self.assertRaises(AccessError):
            renewed.write({'renewed_from_id': False})

    def test_internal_auditor_has_read_only_contract_access(self):
        agreement = self.agreement()
        auditor = self.env['res.users'].create({'name': 'Contract auditor', 'login': 'contract-auditor15',
            'group_ids': [Command.set(self.env.ref('equipment_operations_management.group_internal_auditor').ids)]})
        self.assertEqual(agreement.with_user(auditor).read(['terms'])[0]['terms'], 'Parts and labor')
        with self.assertRaises(AccessError):
            agreement.with_user(auditor).write({'terms': 'Unauthorized amendment'})
        agreement.with_user(self.manager).action_activate()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['maintenance.request'].with_user(auditor).create({'name': 'Audit association attempt',
                'equipment_id': self.asset.id, 'equipment_service_agreement_id': agreement.id})
