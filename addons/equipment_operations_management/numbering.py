"""Repeat-safe numbering setup and repair of legacy technical placeholders."""
import logging
import re

from markupsafe import Markup
from odoo import api, SUPERUSER_ID
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import SQL

_logger = logging.getLogger(__name__)


def ensure_shared_sequences(env, templates):
    if not env.su:
        raise AccessError(env._('Numbering setup is only available during module installation or upgrade.'))
    sequences = env['ir.sequence'].with_context(active_test=False)
    for template in templates:
        if sequences.search_count([('code', '=', template.code), ('company_id', '=', False)], limit=1):
            continue
        fallback = template.copy({'company_id': False, 'number_next': template.number_next_actual})
        env['ir.model.data'].create({'module': 'equipment_operations_management',
            'name': 'numbering_fallback_' + template.code.replace('.', '_'),
            'model': 'ir.sequence', 'res_id': fallback.id, 'noupdate': True})


def repair_legacy_placeholders(cr):
    """Pre-upgrade only: preserve real references, repair New with an internal audit note.

    Uses stable native sequence/message APIs and SQL for the old custom schema;
    current addon fields may not have been initialized at this migration stage.
    Never commits or sends notifications. Duplicate real numbers block migration.
    """
    env = api.Environment(cr, SUPERUSER_ID, {})
    owners = ['equipment_operations_management', 'equipment_operations_fuel',
              'equipment_operations_inspection', 'equipment_operations_dashboard',
              'equipment_operations_commercial', 'equipment_operations_account']
    metadata = env['ir.model.data'].search([('model', '=', 'ir.sequence'), ('module', 'in', owners)])
    templates = env['ir.sequence'].with_context(active_test=False).browse(metadata.mapped('res_id')).exists()
    ensure_shared_sequences(env, templates)
    counts = {}
    for code in sorted(set(templates.mapped('code'))):
        if not re.fullmatch(r'equipment\.operation\.[a-z_.]+', code):
            continue
        table = code.replace('.', '_')
        cr.execute('SELECT to_regclass(%s)', [table])
        if not cr.fetchone()[0]:
            continue
        cr.execute('SELECT attname FROM pg_attribute WHERE attrelid = %s::regclass AND NOT attisdropped', [table])
        if not {'id', 'company_id', 'name'} <= {row[0] for row in cr.fetchall()}:
            continue
        cr.execute(SQL("SELECT company_id, name FROM %s WHERE name != 'New' GROUP BY company_id, name HAVING count(*) > 1 LIMIT 1", SQL.identifier(table)))
        if cr.fetchone():
            raise ValidationError(env._('Existing document numbers are duplicated. Resolve the numbering conflict before upgrading.'))
        cr.execute(SQL("SELECT id, company_id FROM %s WHERE name = 'New' ORDER BY id FOR UPDATE", SQL.identifier(table)))
        for record_id, company_id in cr.fetchall():
            company = env['res.company'].browse(company_id)
            number = env['ir.sequence'].with_company(company).next_by_code(code)
            if not number or number == 'New':
                raise ValidationError(env._('Document numbering is not configured. Ask an administrator to configure the sequence before creating this document.'))
            cr.execute(SQL('SELECT id FROM %s WHERE company_id = %s AND name = %s LIMIT 1', SQL.identifier(table), company_id, number))
            if cr.fetchone():
                raise ValidationError(env._('The configured sequence would duplicate a document number. Review the sequence counter before upgrading.'))
            cr.execute(SQL("UPDATE %s SET name = %s WHERE id = %s AND name = 'New'", SQL.identifier(table), number, record_id))
            audit_env = env(context={'lang': 'ar_001' if env['res.lang'].search_count([('code', '=', 'ar_001'), ('active', '=', True)]) else 'en_US'})
            body = Markup('<p>%s</p>') % audit_env._(
                'Automatic document number assigned during upgrade: %(number)s. Previous technical placeholder: %(previous)s. Workflow decisions and financial amounts are unchanged.',
                number=number, previous='New')
            # Direct internal note: no followers, emails, activities or outgoing messages.
            audit_env['mail.message'].create({'model': code, 'res_id': record_id,
                'body': body, 'message_type': 'notification', 'email_from': False, 'reply_to': False,
                'subtype_id': env.ref('mail.mt_note').id, 'author_id': env.user.partner_id.id})
            counts[code] = counts.get(code, 0) + 1
    if counts:
        _logger.info('Legacy numbering placeholders repaired with internal audit notes: %s', counts)
    return counts
