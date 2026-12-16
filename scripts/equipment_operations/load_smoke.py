"""Isolated HTTP workload and database/filestore restore drill on the current code.

Never uses the operational database as a template. Metrics describe this explicit
synthetic workload, not a production SLA or licensed Enterprise acceptance.
"""
import argparse
import concurrent.futures
import configparser
import hashlib
import http.cookiejar
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

import psycopg2
from psycopg2 import sql
import odoo
from odoo import api, Command, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.tools import config

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--equipment-count', type=int, default=5000)
parser.add_argument('--users', type=int, default=10)
parser.add_argument('--queries-per-user', type=int, default=20)
parser.add_argument('--http-port', type=int, default=8073)
parser.add_argument('--fixture-settings', type=Path, help='Optional private acceptance fixture IDs for financial restore verification')
parser.add_argument('--pg-container', help='Optional PostgreSQL Docker container for matching-version dump/restore clients')
args, odoo_args = parser.parse_known_args()
assert 1 <= args.users <= 40 and args.equipment_count >= 100 and args.queries_per_user >= 3
assert args.http_port not in (22, 8069, 8000, 8001, 8080, 8081, 8082, 8083, 8085, 9222, 31460, 50002)
with socket.socket() as port_probe:
    port_probe.bind(('127.0.0.1', args.http_port))
config.parse_config(odoo_args)
odoo.modules.module.initialize_sys_path()
root = Path(__file__).resolve().parents[2]
template = config['db_name'][0]
assert template.startswith(('eq_', 'equipment_fresh', 'equipment_final', 'equipment_clean', 'equipment_acceptance'))
assert template != 'equipment_operations', 'Operational database is never a workload template'
assert shutil.disk_usage(config['data_dir']).free >= 512 * 1024**2, 'At least 512 MiB free space is required before the isolated load/restore drill'
connection_args = dict(host=config['db_host'], port=config['db_port'], user=config['db_user'], password=config['db_password'])
connection = psycopg2.connect(dbname='postgres', **connection_args)
connection.autocommit = True
database = 'eq_load_' + uuid.uuid4().hex[:10]
restored = database + '_restored'
filestore = Path(config['data_dir']) / 'filestore'
server = None
log = None
acceptance = json.loads(args.fixture_settings.read_text()) if args.fixture_settings else None
if acceptance:
    assert acceptance.get('demo_only') and acceptance['database'] == template
args.output.parent.mkdir(parents=True, exist_ok=True)


def financial_snapshot(env):
    ids=acceptance['ids']
    invoices=env['account.move'].browse(ids['invoices'])
    scope=acceptance.get('financial_scope')
    if not scope:
        original=env['equipment.operation.dashboard'].browse(ids['dashboard']).exists()
        assert original, 'Supply financial_scope when the original transient report has expired'
        scope={'company_id':original.company_id.id,'equipment_id':original.equipment_id.id,
               'date_from':original.date_from,'date_to':original.date_to}
    assert set(scope)=={'company_id','equipment_id','date_from','date_to'}
    assert scope['company_id']==ids['company'] and scope['equipment_id']==ids['equipment']
    # Recompute from immutable financial sources; transient dashboard persistence
    # is not a financial retention guarantee and may expire during a restore drill.
    dashboard=env['equipment.operation.dashboard'].create(scope)
    for field,expected in acceptance.get('expected_financials',{}).items():
        assert field in {'posted_external_revenue','allocated_posted_cost','allocated_result'}
        assert dashboard[field]==expected, (field,expected,dashboard[field])
    log=env['equipment.operation.log'].browse(ids['log'])
    employee=log.assignment_id.operation_employee_id
    return {'invoice_count':len(invoices.exists()), 'invoice_states':invoices.mapped('state'),
            'invoice_untaxed':sum(invoices.mapped('amount_untaxed')),
            'sale_invoiced_quantity':sum(env['sale.order'].browse(ids['sale']).order_line.mapped('qty_invoiced')),
            'request_state':env['equipment.operation.request'].browse(ids['request']).state,
            'operator_employee_id':employee.id if employee else False,
            'operator_employee_user_id':employee.user_id.id if employee else False,
            'approved_preoperation_inspections':env['equipment.operation.inspection'].search_count([
                ('equipment_id','=',ids['equipment']),('kind','=','pre'),('state','=','approved')]),
            'allocated_posted_cost':dashboard.allocated_posted_cost,
            'posted_external_revenue':dashboard.posted_external_revenue,
            'allocated_result':dashboard.allocated_result,
            'attachment_sha256':hashlib.sha256(env['ir.attachment'].browse(ids['attachment']).raw).hexdigest()}


def pg_command(action, path):
    if args.pg_container:
        command = ['docker', '--host=unix:///var/run/docker.sock', 'exec', '-i', args.pg_container,
                   action, '-U', config['db_user']]
    else:
        binary = shutil.which(action)
        assert binary, f'{action} is required, or supply --pg-container'
        command = [binary, '-h', config['db_host'], '-p', str(config['db_port']), '-U', config['db_user']]
    environment = os.environ.copy()
    if config['db_password']:
        environment['PGPASSWORD'] = config['db_password']
    if action == 'pg_dump':
        with path.open('wb') as target:
            subprocess.run(command + ['-Fc', '-d', database], stdout=target, check=True, env=environment)
    else:
        with path.open('rb') as source:
            subprocess.run(command + ['--exit-on-error', '-d', restored], stdin=source, check=True, env=environment)


def stop_server():
    global server
    if server and server.poll() is None:
        server.send_signal(signal.SIGINT)
        server.wait(timeout=45)
    server = None


try:
    with connection.cursor() as cr:
        cr.execute('SELECT count(*) FROM pg_stat_activity WHERE datname=%s',[template])
        assert cr.fetchone()[0] == 0, 'Stop the disposable template server before cloning it'
        cr.execute(sql.SQL('CREATE DATABASE {} TEMPLATE {}').format(sql.Identifier(database), sql.Identifier(template)))
    if (filestore / template).exists():
        shutil.copytree(filestore / template, filestore / database)
    with Registry(database).cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        installed = env['ir.module.module'].search([('name', '=like', 'equipment_operations_%'), ('state', '=', 'installed')])
        assert len(installed) == 9
        financial_before = financial_snapshot(env) if acceptance else None
        versions = {module.name: module.latest_version for module in installed}
        site = env['equipment.operation.location'].create({'name': 'ISOLATED LOAD YARD', 'code': 'LOAD-TEST'})
        category = env['maintenance.equipment.category'].create({'name': 'ISOLATED LOAD CATEGORY'})
        assets = env['maintenance.equipment'].with_context(tracking_disable=True, mail_create_nolog=True).create([
            {'name': f'LOAD TEST {n}', 'operation_code': f'LOAD-{n}', 'operation_enabled': True,
             'category_id': category.id, 'operation_location_id': site.id} for n in range(args.equipment_count)])
        credentials = []
        users = env['res.users']
        for n in range(args.users):
            password = secrets.token_urlsafe(24)
            login = f'{database}-user-{n}'
            user = env['res.users'].create({'name': f'ISOLATED LOAD USER {n}', 'login': login,
                'password': password, 'company_id': env.company.id, 'company_ids': [Command.set(env.company.ids)],
                'group_ids': [Command.set(env.ref('equipment_operations_management.group_operator').ids)],
                'equipment_location_ids': [Command.set(site.ids)]})
            credentials.append((login, password)); users |= user
        proof = b'Current equipment release: database and filestore restore evidence'
        attachment = env['ir.attachment'].create({'name': 'LOAD RESTORE PROOF', 'raw': proof,
            'res_model': 'maintenance.equipment', 'res_id': assets[0].id})
        meter = env['equipment.operation.meter'].create({'name': 'Restore meter', 'equipment_id': assets[0].id,
            'uom_id': env.ref('uom.product_uom_hour').id})
        reading = env['equipment.operation.meter.reading'].create({'meter_id': meter.id, 'value': 123.125})
        operation = env['equipment.operation.type'].create({'name': 'Restore dispatch', 'qualification_required': False})
        from datetime import timedelta
        start = odoo.fields.Datetime.now() + timedelta(days=2)
        end = start + timedelta(hours=2)
        request = env['equipment.operation.request'].create({'requester_id': users[0].id,
            'location_id': site.id, 'category_id': category.id, 'operation_type_id': operation.id,
            'purpose': 'Isolated restoration of released dispatch', 'planned_start': start, 'planned_end': end,
            'uom_id': env.ref('uom.product_uom_unit').id})
        request.action_submit()
        if request.approval_ids:
            for number, step in enumerate(request.approval_ids.sorted('sequence')):
                # Synthetic users in our owned clone follow the template's real
                # approval tiers; never deactivate or bypass its policy.
                approver = env['res.users'].with_context(no_reset_password=True).create({
                    'name': f'ISOLATED LOAD APPROVER {number}',
                    'login': database + '-approver-' + str(number), 'password': secrets.token_urlsafe(24),
                    'company_id': env.company.id, 'company_ids': [Command.set(env.company.ids)],
                    'equipment_location_ids': [Command.set(site.ids)],
                    'group_ids': [Command.set(list({step.group_id.id,
                        env.ref('equipment_operations_management.group_supervisor').id}))]})
                request.with_user(approver).action_approve()
        else:
            request.action_approve()
        order = env['equipment.operation.order'].browse(request.action_create_order()['res_id'])
        assignment = env['equipment.operation.assignment'].create({'order_id': order.id, 'equipment_id': assets[0].id,
            'operator_id': users[0].id, 'planned_start': start, 'planned_end': end})
        order.action_schedule(); assert request.state == 'assigned'
        evidence_ids = {'attachment': attachment.id, 'reading': reading.id, 'request': request.id,
                        'order': order.id, 'assignment': assignment.id, 'site': site.id}
        company_id = env.company.id
        cr.commit()  # Own disposable fixture transaction, visible to HTTP workers.
    with tempfile.TemporaryDirectory(prefix='eq-load-private-') as private_dir:
        private = Path(private_dir)
        server_config = configparser.ConfigParser()
        server_config['options'] = {'addons_path': ','.join(config['addons_path']), 'data_dir': str(config['data_dir']),
            'db_host': str(config['db_host']), 'db_port': str(config['db_port']), 'db_user': str(config['db_user']),
            'db_password': str(config['db_password'] or ''), 'db_name': database, 'dbfilter': '^'+re.escape(database)+'$',
            'http_interface': '127.0.0.1', 'http_port': str(args.http_port), 'workers': '0',
            'max_cron_threads': '0', 'list_db': 'False', 'admin_passwd': secrets.token_urlsafe(32)}
        private_config = private / 'server.conf'
        with private_config.open('w') as f: server_config.write(f)
        os.chmod(private_config, 0o600)
        log = (args.output.parent / 'load-server.log').open('wb')
        server = subprocess.Popen([sys.executable, str(root/'odoo-bin'), '-c', str(private_config)],
            cwd=root, stdout=log, stderr=log)
        base = f'http://127.0.0.1:{args.http_port}'
        for _ in range(150):
            try:
                urllib.request.urlopen(base+'/web/login', timeout=2).close(); break
            except OSError:
                assert server.poll() is None, 'Isolated workload server stopped'
                time.sleep(.2)
        else: raise AssertionError('Isolated workload server did not become ready')

        def worker(credential):
            client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            def rpc(model, method, values, kwargs=None):
                params = {'model': model, 'method': method, 'args': values,
                          'kwargs': dict(kwargs or {}, context={'allowed_company_ids': [company_id], 'tz':'UTC'})}
                return send('/web/dataset/call_kw/'+model+'/'+method, params)
            def send(route, params):
                request = urllib.request.Request(base+route,
                    data=json.dumps({'jsonrpc':'2.0','method':'call','params':params}).encode(),
                    headers={'Content-Type':'application/json'})
                with client.open(request, timeout=45) as response: value=json.load(response)
                assert 'error' not in value, value.get('error'); return value['result']
            assert send('/web/session/authenticate', {'db':database,'login':credential[0],'password':credential[1]})['uid']
            dashboard = rpc('equipment.operation.dashboard','create',[{'company_id':company_id,'location_id':evidence_ids['site']}])
            results = []
            domain = [['operation_code','=like','LOAD-%']]
            for n in range(args.queries_per_user):
                start = time.perf_counter(); kind = ('count','cards','dashboard')[n % 3]
                if kind == 'count': assert rpc('maintenance.equipment','search_count',[domain]) == args.equipment_count
                elif kind == 'cards':
                    rows = rpc('maintenance.equipment','search_read',[domain],{'limit':40,'fields':[
                        'operation_code','operation_state','operation_dispatch_ready','operation_next_maintenance_at',
                        'approved_operating_hours','operation_month_utilization','operation_month_utilization_defined']})
                    assert len(rows) == min(40,args.equipment_count)
                else:
                    rows = rpc('equipment.operation.dashboard','read',[[dashboard],['equipment_count','available_count','operating_hours']])
                    assert rows[0]['equipment_count'] == args.equipment_count
                results.append((kind,time.perf_counter()-start))
            return results
        start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.users) as pool:
            measurements = [row for result in pool.map(worker,credentials) for row in result]
        elapsed = time.perf_counter()-start
        stop_server(); log.close(); log=None
        archive = private / 'database.dump'
        dump_started = time.perf_counter(); pg_command('pg_dump',archive)
        with connection.cursor() as cr: cr.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(restored)))
        pg_command('pg_restore',archive)
        if (filestore/database).exists(): shutil.copytree(filestore/database,filestore/restored)
        restore_elapsed = time.perf_counter()-dump_started
        with Registry(restored).cursor() as cr:
            env=api.Environment(cr,SUPERUSER_ID,{})
            assert env['ir.attachment'].browse(evidence_ids['attachment']).raw == proof
            assert env['equipment.operation.meter.reading'].browse(evidence_ids['reading']).value == 123.125
            assert env['equipment.operation.request'].browse(evidence_ids['request']).state == 'assigned'
            assert env['equipment.operation.order'].browse(evidence_ids['order']).request_id.id == evidence_ids['request']
            assert env['equipment.operation.assignment'].browse(evidence_ids['assignment']).state == 'reserved'
            assert env['maintenance.equipment'].search_count([('operation_code','=like','LOAD-%')]) == args.equipment_count
            financial_after = financial_snapshot(env) if acceptance else None
            assert financial_after == financial_before
            for name,version in versions.items():
                assert env['ir.module.module'].search([('name','=',name)]).latest_version == version
        timings=[row[1] for row in measurements]
        result={'equipment':args.equipment_count,'concurrent_restricted_users':args.users,
            'measured_http_requests':len(measurements),'http_errors':0,'wall_seconds':round(elapsed,3),
            'median_seconds':round(statistics.median(timings),3),'p95_seconds':round(sorted(timings)[math.ceil(len(timings)*.95)-1],3),
            'operations':{kind:sum(1 for row in measurements if row[0]==kind) for kind in ('count','cards','dashboard')},
            'database_filestore_restore':'PASS','retained_dispatch_stage':'assigned','retained_meter_reading':123.125,
            'attachment_sha256':hashlib.sha256(proof).hexdigest(),'restore_drill_seconds':round(restore_elapsed,3),
            'financial_restore':financial_after,'addon_versions':versions,'scope':'Synthetic local count/card/dashboard HTTP workload and restore drill; not production or Odoo.sh certification'}
        args.output.write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result))
finally:
    stop_server()
    if log: log.close()
    for owned in (restored,database):
        odoo.sql_db.close_db(owned)
        with connection.cursor() as cr:
            cr.execute('SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s AND pid<>pg_backend_pid()',[owned])
            cr.execute(sql.SQL('DROP DATABASE IF EXISTS {}').format(sql.Identifier(owned)))
        shutil.rmtree(filestore/owned,ignore_errors=True)
    connection.close()
