"""Verify approval decisions using ordinary users in independent transactions.

Only accepts an explicitly disposable eq_approval_race* database. Run both
EQ_APPROVAL_RACE=same_user and EQ_APPROVAL_RACE=distinct_users on a fresh clone.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

import odoo
import psycopg2
from odoo import api, Command, SUPERUSER_ID
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from odoo.tools import config

config.parse_config(sys.argv[1:])
assert len(config['db_name']) == 1 and config['db_name'][0].startswith('eq_approval_race'), 'Use a disposable approval race database'
odoo.modules.module.initialize_sys_path()
registry = Registry(config['db_name'][0])
scenario = os.environ.get('EQ_APPROVAL_RACE', 'same_user')
assert scenario in ('same_user', 'distinct_users')
with registry.cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {})
    company = env['res.company'].create({'name': 'Isolated approval race ' + scenario})
    env = env(context={'allowed_company_ids': company.ids})
    group = env.ref('equipment_operations_management.group_manager')

    def actor(key, role):
        return env['res.users'].create({'name': key, 'login': scenario + '-' + key,
            'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set(role.ids)]})

    requester = actor('requester', env.ref('equipment_operations_management.group_requester'))
    first = actor('first', group)
    second = first if scenario == 'same_user' else actor('second', group)
    location = env['equipment.operation.location'].create({'name': 'Isolated Yard', 'code': 'RACE'})
    category = env['maintenance.equipment.category'].create({'name': 'Isolated Category', 'company_id': company.id})
    operation = env['equipment.operation.type'].create({'name': 'Isolated Operation'})
    env['equipment.operation.approval.rule'].create([
        {'name': 'First', 'sequence': 10, 'group_id': group.id},
        {'name': 'Second', 'sequence': 20, 'group_id': group.id}])
    start = datetime(2027, 4, 1, 8)
    request = env['equipment.operation.request'].with_user(requester).create({
        'company_id': company.id, 'location_id': location.id, 'category_id': category.id,
        'operation_type_id': operation.id, 'purpose': 'Isolated concurrent approval test',
        'planned_start': start, 'planned_end': start + timedelta(hours=2),
        'uom_id': env.ref('uom.product_uom_unit').id})
    request.action_submit()
    request_id, company_id = request.id, company.id
    user_ids = [first.id, second.id]
    cr.commit()  # Test fixture visibility; never an application commit.

barrier = Barrier(2)


def contend(worker):
    retries = 0
    for attempt in range(5):
        try:
            with registry.cursor() as cr:
                env = api.Environment(cr, user_ids[worker], {'allowed_company_ids': [company_id]})
                request = env['equipment.operation.request'].browse(request_id)
                request.read(['state'])
                if attempt == 0:
                    barrier.wait(timeout=20)
                request.action_approve()
                cr.commit()  # Models an ordinary completed RPC on this disposable DB.
                return {'result': 'accepted', 'retries': retries}
        except psycopg2.errors.SerializationFailure:
            retries += 1
        except UserError:
            return {'result': 'rejected_independence', 'retries': retries}
    raise AssertionError('Approval transaction retries did not settle')


with ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(contend, range(2)))
with registry.cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {'allowed_company_ids': [company_id]})
    request = env['equipment.operation.request'].browse(request_id)
    approved = request.approval_ids.filtered(lambda step: step.state == 'approved')
    expected = 1 if scenario == 'same_user' else 2
    assert len(approved) == len(approved.approver_id) == expected
    assert request.state == ('submitted' if scenario == 'same_user' else 'approved')
    assert all(requester.id != step.approver_id.id for step in approved)
    assert sorted(result['result'] for result in results) == (
        ['accepted', 'rejected_independence'] if scenario == 'same_user' else ['accepted', 'accepted'])
print(json.dumps({'approval_race': scenario, 'status': 'PASS', 'approved_tiers': expected,
                  'ordinary_user_transactions': True, 'results': results}))
