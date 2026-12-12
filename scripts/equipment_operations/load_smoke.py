"""Disposable 5,000-asset / ten-user native HTTP register load and backup/restore check.

Local acceptance evidence, not an Enterprise or production workload SLA.
"""

import concurrent.futures
import http.cookiejar
import json
from pathlib import Path
import secrets
import signal
import shutil
import statistics
import subprocess
import sys
import time
import urllib.request
import uuid
import psycopg2
from psycopg2 import sql
import odoo
from odoo import api, Command, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.tools import config

root = Path(__file__).resolve().parents[2]
config.parse_config(sys.argv[1:])
odoo.modules.module.initialize_sys_path()
template = config["db_name"][0]
assert template.startswith("eq_"), "Use only a disposable project test database"
database = "eq_load_" + uuid.uuid4().hex[:8]
connection = psycopg2.connect(
    host=config["db_host"], user=config["db_user"], dbname="postgres"
)
connection.autocommit = True
with connection.cursor() as cr:
    cr.execute(
        sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
            sql.Identifier(database), sql.Identifier(template)
        )
    )
server = None
restore = database + "_restored"
archive = Path("/workspace") / (database + ".dump")
filestore = Path(config["data_dir"]) / "filestore"
try:
    with Registry(database).cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        site = env["equipment.operation.location"].create(
            {"name": "LOAD TEST YARD", "code": "LOAD-TEST"}
        )
        category = env["maintenance.equipment.category"].create(
            {"name": "LOAD TEST EQUIPMENT"}
        )
        assets = (
            env["maintenance.equipment"]
            .with_context(tracking_disable=True, mail_create_nolog=True)
            .create(
                [
                    {
                        "name": f"LOAD TEST {n}",
                        "operation_code": f"LOAD-{n}",
                        "operation_enabled": True,
                        "category_id": category.id,
                        "operation_location_id": site.id,
                    }
                    for n in range(5000)
                ]
            )
        )
        credentials = []
        for n in range(10):
            password = secrets.token_urlsafe(24)
            login = f"{database}-user-{n}"
            env["res.users"].create(
                {
                    "name": f"LOAD TEST USER {n}",
                    "login": login,
                    "password": password,
                    "company_id": env.company.id,
                    "company_ids": [Command.set(env.company.ids)],
                    "group_ids": [
                        Command.set(
                            env.ref(
                                "equipment_operations_management.group_requester"
                            ).ids
                        )
                    ],
                }
            )
            credentials.append((login, password))
        expected = len(assets)
        attachment = env["ir.attachment"].create(
            {
                "name": "LOAD TEST BACKUP DOCUMENT",
                "raw": b"Equipment backup and filestore acceptance proof",
                "res_model": "maintenance.equipment",
                "res_id": assets[0].id,
            }
        )
        attachment_id = attachment.id
        cr.commit()  # Own disposable fixture cursor, visible to independent HTTP transactions.
    base = "http://127.0.0.1:8073"
    log = open("/workspace/eq-load-server.log", "wb")
    server = subprocess.Popen(
        [
            sys.executable,
            str(root / "odoo-bin"),
            "-d",
            database,
            "--db_host=" + config["db_host"],
            "--db_user=" + config["db_user"],
            "--addons-path=" + str(root / "addons"),
            "--http-interface=127.0.0.1",
            "--http-port=8073",
            "--workers=0",
            "--max-cron-threads=0",
            "--no-database-list",
            "--db-filter=^" + database + "$",
        ],
        cwd=root,
        stdout=log,
        stderr=log,
    )
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/web/login", timeout=2).close()
            break
        except OSError:
            time.sleep(0.2)

    def worker(credential):
        client = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

        def rpc(route, params):
            data = json.dumps(
                {"jsonrpc": "2.0", "method": "call", "params": params}
            ).encode()
            request = urllib.request.Request(
                base + route, data=data, headers={"Content-Type": "application/json"}
            )
            with client.open(request, timeout=30) as response:
                value = json.load(response)
            assert "error" not in value, value.get("error")
            return value["result"]

        assert rpc(
            "/web/session/authenticate",
            {"db": database, "login": credential[0], "password": credential[1]},
        )["uid"]
        measurements = []
        for _ in range(20):
            start = time.perf_counter()
            count = rpc(
                "/web/dataset/call_kw/maintenance.equipment/search_count",
                {
                    "model": "maintenance.equipment",
                    "method": "search_count",
                    "args": [[["operation_code", "=like", "LOAD-%"]]],
                    "kwargs": {},
                },
            )
            assert count == expected, (count, expected)
            measurements.append(time.perf_counter() - start)
        return measurements

    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        timings = [t for row in pool.map(worker, credentials) for t in row]
    elapsed = time.perf_counter() - started
    server.send_signal(signal.SIGINT)
    server.wait(timeout=30)
    server = None
    log.close()
    # Backup and restore the disposable DB; verify native module registry and source fixture counts.
    pg_bin = Path(
        "/workspace/eq-venv/lib/python3.12/site-packages/pgserver/pginstall/bin"
    )
    subprocess.run(
        [
            str(pg_bin / "pg_dump"),
            "-h",
            config["db_host"],
            "-U",
            config["db_user"],
            "-Fc",
            "-f",
            str(archive),
            database,
        ],
        check=True,
    )
    with connection.cursor() as cr:
        cr.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restore)))
    subprocess.run(
        [
            str(pg_bin / "pg_restore"),
            "-h",
            config["db_host"],
            "-U",
            config["db_user"],
            "-d",
            restore,
            str(archive),
        ],
        check=True,
    )
    shutil.copytree(filestore / database, filestore / restore)
    with Registry(restore).cursor() as cr:
        restored_env = api.Environment(cr, SUPERUSER_ID, {})
        assert (
            restored_env["ir.attachment"].browse(attachment_id).raw
            == b"Equipment backup and filestore acceptance proof"
        )
        assert (
            restored_env["equipment.operation.meter.reading"].search_count(
                [("value", "=", 123.125)]
            )
            >= 1
        )
    with psycopg2.connect(
        host=config["db_host"], user=config["db_user"], dbname=restore
    ) as restored:
        with restored.cursor() as cr:
            cr.execute(
                "SELECT count(*) FROM maintenance_equipment WHERE operation_code LIKE 'LOAD-%%'"
            )
            assert cr.fetchone()[0] == 5000
            cr.execute(
                "SELECT count(*) FROM ir_module_module WHERE name LIKE 'equipment_operations_%%' AND state='installed'"
            )
            assert cr.fetchone()[0] == 9
    result = {
        "equipment": 5000,
        "distinct_restricted_users": 10,
        "concurrent_sessions": 10,
        "successful_requests": len(timings),
        "http_errors": 0,
        "wall_seconds": round(elapsed, 3),
        "median_seconds": round(statistics.median(timings), 3),
        "p95_seconds": round(sorted(timings)[int(len(timings) * 0.95) - 1], 3),
        "backup_restore": "PASS",
        "filestore_restore": "PASS",
        "retained_meter_reading": "PASS",
        "scope": "Local native HTTP register queries and database/filestore restore; not full operational soak or Enterprise/Odoo.sh acceptance",
    }
    target = root / "docs/equipment_operations/evidence/gap-1.3/load-restore.json"
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
finally:
    if server and server.poll() is None:
        server.send_signal(signal.SIGINT)
        server.wait(timeout=30)
    for db in [restore, database]:
        with connection.cursor() as cr:
            cr.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s AND pid<>pg_backend_pid()",
                [db],
            )
            cr.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(db)))
    connection.close()
    archive.unlink(missing_ok=True)
    for name in [database, restore]:
        shutil.rmtree(filestore / name, ignore_errors=True)
