"""Export actual registry data dictionary and translation templates from Odoo 19."""

import io
import ast
import json
import sys
import polib
from pathlib import Path
import odoo
from odoo import api, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.tools import config
from odoo.tools.translate import trans_export

config.parse_config(sys.argv[1:])
odoo.modules.module.initialize_sys_path()
root = Path(__file__).resolve().parents[2]
modules = sorted(
    p.name
    for p in (root / "addons").glob("equipment_operations_*")
    if (p / "__manifest__.py").exists()
)
with Registry(config["db_name"][0]).cursor() as cr:
    env = api.Environment(cr, SUPERUSER_ID, {})
    dictionary = {}
    for name in sorted(env.registry.models):
        if name.startswith("equipment.operation.") or name in {
            "maintenance.equipment",
            "maintenance.equipment.category",
            "maintenance.request",
            "fleet.vehicle",
            "hr.employee",
            "res.users",
            "res.company",
            "stock.picking",
            "stock.move",
            "sale.order",
            "sale.order.line",
            "purchase.order",
            "purchase.order.line",
            "account.move.line",
            "account.analytic.line",
        }:
            model = env[name]
            dictionary[name] = {
                "description": model._description,
                "fields": {
                    key: {
                        "label": field.string,
                        "type": field.type,
                        "relation": field.comodel_name or None,
                        "required": field.required,
                        "readonly": field.readonly,
                        "stored": field.store,
                        "groups": field.groups or None,
                        "selection": field._description_selection(env)
                        if field.type == "selection"
                        else None,
                        "help": field.help or None,
                    }
                    for key, field in sorted(model._fields.items())
                    if not key.startswith(("message_", "activity_"))
                    and (
                        name.startswith("equipment.operation.")
                        or any(
                            module.startswith("equipment_operations_")
                            for module in field._modules
                        )
                    )
                },
            }
    (root / "docs/equipment_operations/DATA_DICTIONARY.json").write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2, default=str) + "\n"
    )
    for module in modules:
        buffer = io.BytesIO()
        trans_export(None, [module], buffer, "po", env)
        directory = root / "addons" / module / "i18n"
        directory.mkdir(exist_ok=True)
        catalog = polib.pofile(buffer.getvalue().decode())
        # Module metadata has base.module_* XML IDs, so ordinary per-addon
        # exports omit the application name. Include its native translatable
        # shortdesc to keep Apps-screen names in the supported i18n framework.
        title = ast.literal_eval((directory.parent / "__manifest__.py").read_text())["name"]
        entry = catalog.find(title)
        if entry is None:
            entry = polib.POEntry(msgid=title, comment="module: " + module)
            catalog.append(entry)
        reference = (f"model:ir.module.module,shortdesc:base.module_{module}", "")
        if reference not in entry.occurrences:
            entry.occurrences.append(reference)
        catalog.save(str(directory / (module + ".pot")))
print(json.dumps({"modules": len(modules), "models": len(dictionary)}))
