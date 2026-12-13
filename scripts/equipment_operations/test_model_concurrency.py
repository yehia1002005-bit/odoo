"""Independent-transaction order-factory/pricing races on a disposable test DB.

Never run against production: committed fixtures are required for worker visibility.
Use EQ_MODEL_RACE=order_factory|order_factory_lines|rate_scope.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

import psycopg2
import odoo
from odoo import api, Command, SUPERUSER_ID
from odoo.exceptions import ValidationError
from odoo.modules.registry import Registry
from odoo.tools import config

config.parse_config(sys.argv[1:])
odoo.modules.module.initialize_sys_path()
registry = Registry(config['db_name'][0])
resource = os.environ.get('EQ_MODEL_RACE', 'order_factory')
assert resource in ('order_factory', 'order_factory_lines', 'rate_scope')
with registry.cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {})
    start = datetime(2027, 3, 1, 8)
    if resource.startswith('order_factory'):
        site = env['equipment.operation.location'].create({'name': resource, 'code': resource})
        category = env['maintenance.equipment.category'].create({'name': resource})
        operation = env['equipment.operation.type'].create({'name': resource, 'qualification_required': False})
        requester = env['res.users'].create({'name': resource, 'login': 'model-race-' + resource,
            'company_id': env.company.id, 'company_ids': [Command.set(env.company.ids)]})
        request = env['equipment.operation.request'].create({
            'requester_id': requester.id, 'location_id': site.id, 'category_id': category.id,
            'operation_type_id': operation.id, 'purpose': 'Disposable factory race',
            'planned_start': start, 'planned_end': start + timedelta(hours=2),
            'uom_id': env.ref('uom.product_uom_unit').id})
        if resource.endswith('_lines'):
            env['equipment.operation.request.line'].create([
                {'request_id': request.id, 'category_id': category.id, 'uom_id': request.uom_id.id}
                for _ in range(2)])
        request.action_submit()
        request.action_approve()
        request_id = request.id
    else:
        product = env['product.product'].create({'name': 'Model race service', 'type': 'service', 'invoice_policy': 'order'})
        values = {'name': 'Rate scope race', 'product_id': product.id, 'price_unit': 50,
                  'sequence': 2717, 'valid_from': start.date(), 'valid_until': start.date()}
    cr.commit()  # Own disposable fixture transaction; never an application commit.

barrier = Barrier(2)


def contend(_worker):
    retries = 0
    for attempt in range(4):
        try:
            with registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                if resource.startswith('order_factory'):
                    request = env['equipment.operation.request'].browse(request_id)
                    request.read(['state'])  # Establish each independent snapshot.
                else:
                    env['res.company'].browse(env.company.id).read(['name'])
                if attempt == 0:
                    barrier.wait(timeout=20)
                if resource.startswith('order_factory'):
                    request.action_create_order()
                    result = sorted(request.order_ids.ids)
                else:
                    result = env['equipment.operation.rate'].create(values).ids
                cr.commit()  # Own worker models a completed RPC transaction.
                return {'result': 'accepted', 'ids': result, 'retries': retries}
        except psycopg2.errors.SerializationFailure:
            retries += 1
        except ValidationError:
            return {'result': 'rejected_duplicate', 'retries': retries}
    raise AssertionError('Native serialization retries did not settle')


with ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(contend, range(2)))
if resource.startswith('order_factory'):
    expected = 2 if resource.endswith('_lines') else 1
    assert all(r['result'] == 'accepted' for r in results), results
    assert results[0]['ids'] == results[1]['ids'] and len(results[0]['ids']) == expected, results
else:
    assert sorted(r['result'] for r in results) == ['accepted', 'rejected_duplicate'], results
print(json.dumps({'model_race': resource, 'status': 'PASS', 'results': results}))
