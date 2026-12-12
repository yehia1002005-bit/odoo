"""Idempotent local Odoo 19 development setup; never configures Odoo.sh/production."""

import argparse
import configparser
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv


ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".equipment-dev"
STATE.mkdir(exist_ok=True, mode=0o700)
CONFIG = STATE / "odoo.conf"
PID = STATE / "odoo.pid"
PORT = int(os.environ.get("EQ_ODOO_PORT", "8069"))
URL = f"http://127.0.0.1:{PORT}/web/login"
MODULES = ",".join(
    sorted(
        p.parent.name
        for p in (ROOT / "addons").glob("equipment_operations_*/__manifest__.py")
    )
)


def run(args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def python_path():
    configured = os.environ.get("EQ_ODOO_PYTHON")
    if configured:
        return Path(configured)
    prepared = Path("/workspace/eq-venv/bin/python")
    return prepared if prepared.exists() else STATE / "venv/bin/python"


def own_process():
    if not PID.exists():
        return None
    pid = int(PID.read_text())
    command = Path(f"/proc/{pid}/cmdline")
    if command.exists() and str(CONFIG).encode() in command.read_bytes():
        return pid
    PID.unlink(missing_ok=True)
    return None


def healthy():
    try:
        with urllib.request.urlopen(URL, timeout=3) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def stop():
    pid = own_process()
    if pid:
        os.kill(pid, signal.SIGINT)
        for _ in range(100):
            if not own_process():
                break
            time.sleep(0.1)
        if own_process():
            raise RuntimeError(
                "Development server is still shutting down; inspect its log."
            )
    PID.unlink(missing_ok=True)


def start():
    if own_process() and healthy():
        print(f"Odoo 19 is ready: {URL}")
        return
    if healthy() and not own_process():
        raise RuntimeError(f"Port {PORT} is already served by another process.")
    if not CONFIG.exists():
        raise RuntimeError("Run ./scripts/dev setup first.")
    environment = dict(os.environ)
    extras = [
        str(Path("/workspace/eq-wkhtml/usr/local/bin")),
        str(Path("/workspace/eq-node/node_modules/.bin")),
    ]
    environment["PATH"] = os.pathsep.join(extras + [environment.get("PATH", "")])
    with (STATE / "console.log").open("ab") as log:
        process = subprocess.Popen(
            [str(python_path()), str(ROOT / "odoo-bin"), "-c", str(CONFIG)],
            cwd=ROOT,
            env=environment,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    PID.write_text(str(process.pid))
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError(f"Odoo exited. Inspect {STATE / 'console.log'}")
        if healthy():
            print(f"Odoo 19 is ready: {URL}")
            return
        time.sleep(0.5)
    raise RuntimeError(f"Odoo startup timed out. Inspect {STATE / 'odoo.log'}")


def setup():
    stop()
    python = python_path()
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(python.parent.parent)
        run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "-r",
                "requirements.txt",
                "pgserver==0.1.4",
            ]
        )
    run(
        [
            str(python),
            "-c",
            "from odoo.release import series; import psycopg2, _rl_renderPM; assert series == '19.0', series",
        ]
    )
    pgdata = Path(
        os.environ.get(
            "EQ_ODOO_PGDATA",
            "/workspace/eq-pgdata"
            if Path("/workspace/eq-pgdata").exists()
            else str(STATE / "postgres"),
        )
    )
    host = os.environ.get("EQ_ODOO_DB_HOST", str(pgdata))
    user = os.environ.get("EQ_ODOO_DB_USER", "eq_odoo")
    database = os.environ.get(
        "EQ_ODOO_DB",
        "eq_visual_review"
        if Path("/workspace/eq-visual-review-settings.json").exists()
        else "equipment_dev",
    )
    # Parameters go through stdin JSON, never shell expansion or printed credentials.
    parameters = {
        "host": host,
        "user": user,
        "password": os.environ.get("EQ_ODOO_DB_PASSWORD"),
        "pgdata": str(pgdata),
        "database": database,
    }
    bootstrap = r"""
import json, sys
from pathlib import Path
import psycopg2
from psycopg2 import sql
p = json.load(sys.stdin)
if p["host"] == p["pgdata"]:
    import pgserver
    server = pgserver.get_server(Path(p["pgdata"]), cleanup_mode=None)
    c = psycopg2.connect(server.get_uri()); c.autocommit = True
    with c.cursor() as cr:
        cr.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", [p["user"]])
        if not cr.fetchone():
            cr.execute(sql.SQL("CREATE ROLE {} LOGIN CREATEDB").format(sql.Identifier(p["user"])))
    c.close()
c = psycopg2.connect(host=p["host"], user=p["user"], password=p["password"], dbname="postgres"); c.autocommit=True
with c.cursor() as cr:
    cr.execute("SELECT 1 FROM pg_database WHERE datname=%s", [p["database"]])
    if not cr.fetchone(): cr.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(p["database"]), sql.Identifier(p["user"])))
c.close()
"""
    run([str(python), "-c", bootstrap], input=json.dumps(parameters), text=True)
    config = configparser.ConfigParser(interpolation=None)
    config["options"] = {
        "addons_path": str(ROOT / "addons"),
        "db_host": host,
        "db_user": user,
        "db_name": database,
        "dbfilter": "^" + database + "$",
        "list_db": "False",
        "http_interface": "127.0.0.1",
        "http_port": str(PORT),
        "workers": "0",
        "max_cron_threads": "0",
        "admin_passwd": secrets.token_urlsafe(32),
        "logfile": str(STATE / "odoo.log"),
    }
    if parameters["password"]:
        config["options"]["db_password"] = parameters["password"]
    with CONFIG.open("w") as stream:
        config.write(stream)
    CONFIG.chmod(0o600)
    # -i installs missing addons, -u updates installed addons; native Odoo preserves data.
    run(
        [
            str(python),
            "odoo-bin",
            "-c",
            str(CONFIG),
            "-i",
            MODULES,
            "-u",
            MODULES,
            "--without-demo",
            "--stop-after-init",
        ]
    )
    configure = r"""
import sys, odoo
from odoo import api, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.tools import config
config.parse_config(["-c", sys.argv[1]]); odoo.modules.module.initialize_sys_path()
with Registry(config["db_name"][0]).cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["ir.config_parameter"].set_param("web.base.url", sys.argv[2])
    env["ir.config_parameter"].set_param("report.url", sys.argv[2])
"""
    run([str(python), "-c", configure, str(CONFIG), f"http://127.0.0.1:{PORT}"])
    start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["setup", "start", "stop", "status"])
    action = parser.parse_args().command
    if action == "status":
        print(f"{URL}: {'ready' if healthy() else 'not running'}")
        sys.exit(0 if healthy() else 1)
    try:
        {"setup": setup, "start": start, "stop": stop}[action]()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
