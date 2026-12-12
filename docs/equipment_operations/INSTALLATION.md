# Installation, configuration and upgrade

Use a development branch based on **19.0**, not the repository default 20.0. Configure
Odoo.sh itself for Odoo 19. Keep the nine addon folders under an addons path; on a
custom-only Odoo.sh repository copy the equipment_operations_* folders rather than
bundling the native Odoo source. Enterprise is supplied/licensed by the platform.
Do not merge into production as part of installation.

1. Back up the development database before upgrading.
2. Update Apps and install Equipment Operations Management.
3. Install optional Dashboard, Inspection, Fuel, Accounting, Commercial, HR, Project
   and Fleet bridges. Commercial installs Accounting/Dashboard transitively.
4. Assign explicit application roles and allowed companies/sites. Installation does
   not grant every internal user equipment or financial authority.
5. Configure sites, categories/properties, operation types, units, equipment, meters
   and qualifications. Core requests use one category and one output unit each.
6. Configure native Stock locations/products for fuel. Category standard fuel rates
   use the selected standard product's stock unit per operating hour.
7. For services use ordered-quantity invoiced service products. Hourly services use
   native Hours; output-based services use exactly the request unit.
8. Configure the native chart, journals, taxes, currencies, analytic plans and invoice
   permissions. Assign Equipment Cost Accountant separately; allocate posted expenses.
9. Activate Arabic `ar_001` and select it on users. Arabic catalogs are checked in;
   TRANSLATION_COVERAGE.json records the actual translated/total counts.

```sh
python odoo-bin -d equipment_test --db_host=127.0.0.1 --db_user=odoo \
  --addons-path=addons \
  -i equipment_operations_management,equipment_operations_commercial,equipment_operations_fuel,equipment_operations_inspection,equipment_operations_hr,equipment_operations_project,equipment_operations_fleet \
  --without-demo --stop-after-init
```

Use `-u` instead of `-i` for upgrade. Add `--test-enable` and `/module` test tags for
all installed/updated equipment addons. The GitHub workflow contains the full command
and rejects missing/zero-test summaries. Cloud verification uses Python 3.12.14,
PostgreSQL 16.2, `/workspace/eq-venv`, `/workspace/eq-pgdata`, role `eq_odoo`.

For the 19.0.1.1.0 visual update, upgrade all installed equipment addons together
(in particular Management, Dashboard, Accounting, Fuel and Inspection), then reload
the browser to fetch the new backend asset bundle. Use `--i18n-overwrite` only when
the supplied Arabic catalogs should replace database-local translation edits.
No data migration, external font, charting package or new runtime addon is required.

Odoo 19 disables demo by default. Use `--with-demo` only on a disposable database.
Demo records are marked DEMO and are loaded only from the manifest demo list.
Production dashboards contain no hardcoded hours, equipment or revenue.

Do not install these addons into Odoo 20. Early unreleased local field names are not
a deployed schema contract; upgrade evidence concerns the final schema with persisted
fixtures. Licensed Enterprise/Odoo.sh validation is separate from local native Odoo tests.
