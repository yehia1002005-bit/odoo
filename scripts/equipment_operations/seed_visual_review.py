"""Seed explicit DEMO operational evidence only in an isolated review database.

The UI has no fixed figures. Every hour/status/capacity below is a normal record
created through native workflow methods. Never use this script on production.
"""

import json
import secrets
import shutil
import sys
from datetime import datetime, timedelta, time
from pathlib import Path
from freezegun import freeze_time
import psycopg2
import odoo
from odoo import api, fields, SUPERUSER_ID, Command
from odoo.modules.registry import Registry
from odoo.tools import config

config.parse_config(sys.argv[1:])
odoo.modules.module.initialize_sys_path()
db = config["db_name"][0]
if db != "eq_visual_review":
    raise ValueError("Only the isolated eq_visual_review database is permitted")
c = psycopg2.connect(host=config["db_host"], user=config["db_user"], dbname="postgres")
c.autocommit = True
with c.cursor() as cursor:
    cursor.execute("CREATE DATABASE eq_visual_review TEMPLATE eq_review")
c.close()
source = Path.home() / ".local/share/Odoo/filestore/eq_review"
if source.exists():
    shutil.copytree(source, source.parent / db, dirs_exist_ok=True)
with Registry(db).cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {})
    company = env.company
    company.name = "شركة المدار للعمليات · تجريبي"
    site = env.ref("equipment_operations_management.demo_location_yard")
    site.name = "تجريبي · الساحة المركزية"
    forklift = env.ref("equipment_operations_management.demo_equipment_forklift")
    crane = env.ref("equipment_operations_management.demo_equipment_crane")
    forklift.name = "تجريبي · رافعة شوكية 5 طن"
    crane.name = "تجريبي · رافعة متحركة 50 طن"
    forklift.category_id.name = "الرافعات الشوكية"
    crane.category_id.name = "الرافعات المتحركة"

    def equipment(name, code, category, model, ownership="owned"):
        cat = env["maintenance.equipment.category"].create({"name": category})
        return env["maintenance.equipment"].create(
            {
                "name": name,
                "operation_code": code,
                "operation_enabled": True,
                "company_id": company.id,
                "operation_location_id": site.id,
                "category_id": cat.id,
                "ownership": ownership,
                "model": model,
            }
        )

    loader = equipment(
        "تجريبي · شيول تحميل", "DEMO-LD-014", "معدات التحميل", "Loader 950"
    )
    generator = equipment(
        "تجريبي · مولد طاقة", "DEMO-GN-008", "المولدات الكهربائية", "250 kVA", "rented"
    )
    excavator = equipment(
        "تجريبي · حفار جنزيري", "DEMO-EX-021", "الحفارات", "Excavator 320"
    )
    handler = equipment(
        "تجريبي · مناولة تلسكوبية", "DEMO-TH-012", "معدات المناولة", "Telehandler 12"
    )
    operator_password = secrets.token_urlsafe(24)
    operator = env["res.users"].create(
        {
            "name": "مشغل تجريبي",
            "login": "eq-visual-operator",
            "password": operator_password,
            "lang": "en_US",
            "company_id": company.id,
            "company_ids": [Command.set(company.ids)],
            "group_ids": [
                Command.set(
                    env.ref("equipment_operations_management.group_operator").ids
                )
            ],
        }
    )
    operation = env["equipment.operation.type"].create(
        {"name": "تجريبي · مناولة تشغيلية"}
    )
    today = fields.Date.today()
    morning = datetime.combine(today, time(6))

    def work_order(asset, start, end):
        env["equipment.operation.operator.qualification"].create(
            {
                "operator_id": operator.id,
                "category_id": asset.category_id.id,
                "certificate": "DEMO Qualification",
                "valid_from": today - timedelta(days=30),
                "valid_until": today + timedelta(days=365),
            }
        )
        with freeze_time(start - timedelta(minutes=30)):
            request = env["equipment.operation.request"].create(
                {
                    "requester_id": operator.id,
                    "location_id": site.id,
                    "operation_type_id": operation.id,
                    "category_id": asset.category_id.id,
                    "purpose": "DEMO visual review workflow",
                    "planned_start": start,
                    "planned_end": end,
                    "uom_id": env.ref("uom.product_uom_unit").id,
                }
            )
            request.action_submit()
            request.action_approve()
            order = env["equipment.operation.order"].browse(
                request.action_create_order()["res_id"]
            )
            assignment = env["equipment.operation.assignment"].create(
                {
                    "order_id": order.id,
                    "equipment_id": asset.id,
                    "operator_id": operator.id,
                    "planned_start": start,
                    "planned_end": end,
                }
            )
            order.action_schedule()
            order.action_start()
        return order, assignment

    def completed_log(asset, start, waiting=False):
        order, assignment = work_order(asset, start, start + timedelta(hours=5))
        log = (
            env["equipment.operation.log"]
            .with_user(operator)
            .create({"assignment_id": assignment.id})
        )
        with freeze_time(start):
            log.action_start()
        with freeze_time(start + timedelta(hours=2)):
            if waiting:
                log.action_pause()
            else:
                log.downtime_reason = "site"
                log.action_record_downtime()
        with freeze_time(start + timedelta(hours=2, minutes=30)):
            log.action_resume()
        with freeze_time(start + timedelta(hours=4)):
            log.completed_quantity = 32
            log.action_finish()
            log.action_submit()
            log.with_user(env.user).action_approve()
            order.action_complete()

    completed_log(forklift, morning, waiting=True)
    completed_log(loader, morning + timedelta(hours=4), waiting=False)
    env["maintenance.request"].create(
        {
            "name": "تجريبي · فحص نظام التبريد",
            "equipment_id": generator.id,
            "company_id": company.id,
            "maintenance_type": "corrective",
        }
    )
    generator.action_set_operation_state("maintenance")
    excavator.action_mark_broken()
    now = fields.Datetime.now()
    order, assignment = work_order(
        handler,
        now - timedelta(minutes=5),
        datetime.combine(today + timedelta(days=1), time()),
    )
    live_log = (
        env["equipment.operation.log"]
        .with_user(operator)
        .create({"assignment_id": assignment.id})
    )
    live_log.action_start()
    for asset in (forklift, crane, loader, generator, excavator, handler):
        capacity = env["equipment.operation.capacity"].create(
            {
                "equipment_id": asset.id,
                "location_id": site.id,
                "date": today,
                "planned_hours": 8,
                "available_hours": 0 if asset in (generator, excavator) else 8,
            }
        )
        capacity.action_approve()
    admin = env.ref("base.user_admin")
    dashboard = (
        env["equipment.operation.dashboard"]
        .with_user(admin)
        .create({"date_from": today, "date_to": today})
    )
    data = json.loads(Path("/workspace/eq-review-settings.json").read_text())
    data.update(
        database=db,
        dashboard_id=dashboard.id,
        equipment_id=forklift.id,
        operator_login=operator.login,
        operator_password=operator_password,
        contact_action=env.ref("base.action_partner_form").id,
    )
    settings = Path("/workspace/eq-visual-review-settings.json")
    settings.write_text(json.dumps(data))
    settings.chmod(0o600)
    cr.commit()  # Own isolated review fixture transaction.
print("DEMO-only visual review records created through real operational workflows.")
