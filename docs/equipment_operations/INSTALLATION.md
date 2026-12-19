# Installation, configuration and upgrade

For this prepared Cloud workspace, run `./scripts/dev setup` from the project (the
workspace scripts/dev forwards to it), then
`curl -fsS http://127.0.0.1:8069/web/login -o /dev/null`.
Setup verifies Odoo 19/dependencies, starts local PostgreSQL when needed, installs or
updates the nine addons without resetting existing development data, configures local
report URLs and waits for the background server's login page. `start`, `stop` and
`status` operate only on its own PID. Config/logs live in ignored `.equipment-dev/`;
credentials are never committed. Defaults reuse this task's isolated review database.
Use EQ_ODOO_DB, EQ_ODOO_DB_HOST, EQ_ODOO_DB_USER, EQ_ODOO_DB_PASSWORD, EQ_ODOO_PYTHON,
EQ_ODOO_PORT or EQ_ODOO_PGDATA to select a different **local development** environment.
On a fresh host, provision native build dependencies from the CI workflow first.
This helper requires the native Odoo 19 source checkout and does not deploy Odoo.sh.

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
   and qualifications. Request lines can each use a different category/output unit;
   each generated work order retains exactly one approved category/unit.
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
and rejects missing/zero-test summaries. Current Cloud verification uses Python 3.12.14, PostgreSQL 17 in the managed
Docker database and `/workspace/odoo-runtime/.venv19`; CI uses PostgreSQL 16.

For the current 19.0.1.8.2 update, upgrade all installed equipment addons together
(in particular Management, Dashboard, Accounting, Fuel and Inspection), then reload
the browser to fetch the new backend asset bundle. Use `--i18n-overwrite` only when
the supplied Arabic catalogs should replace database-local translation edits.
Install `rl-renderPM==4.0.3` from the supplied requirements file for native QR rendering
with Odoo's pinned ReportLab. Odoo.sh supplies PDF infrastructure; on self-hosted
systems install compatible patched-Qt wkhtmltopdf. No external font/CDN/chart package
is required. Commercial's post-migration backfills older sourced service classifications.

Configure parent sites/timezones, rosters if required, separate policy administrator
rights, approval tiers, primary meters, required certificates and meter service plans.
Configure service products/rates and independently approve rental-in contracts.
For finance configure distribution drivers and independently attest classified cost,
capital and cash coverage before interpreting ROI/payback/break-even.

Odoo 19 disables demo by default. Use `--with-demo` only on a disposable database.
Demo records are marked DEMO and are loaded only from the manifest demo list.
Production dashboards contain no hardcoded hours, equipment or revenue.

Do not install these addons into Odoo 20. Early unreleased local field names are not
a deployed schema contract; upgrade evidence concerns the final schema with persisted
fixtures. Licensed Enterprise/Odoo.sh validation is separate from local native Odoo tests.

## Current Cloud workspace (1.8)

The managed Odoo 19 development instance uses `/workspace/odoo19`, database
`equipment_operations`, and `/workspace/odoo-runtime/equipment.conf`. Start/status
commands are `/workspace/odoo-runtime/manage.py start` and `... status`. Access
credentials are stored outside the repository in `/workspace/odoo-runtime/ACCESS.md`.
Do not apply legacy `scripts/dev setup` database assumptions to this managed instance.
For upgrades, back up database and matching filestore, stop the server, then update
all nine installed addons with the same addons path and `--stop-after-init`. Restore
database, filestore and matching code together to roll back. No credentials belong
in release packages. Odoo.sh instructions remain a deployment runbook, not evidence
of an actual Odoo.sh deployment.

The current feature branch is `feature/equipment-readiness-19`. Use the exact release and rollback notes in RELEASE_1_6.md; current execution evidence is in REVIEW_1_8_AR.md.

For 1.7 run the read-only identity/pricing preflight before upgrade. See REVIEW_1_7_AR.md for conflict handling, actual tests and rollback; preserve links and obtain reviewed data corrections instead of automatic merging.

The 1.8 post-migration derives Scheduled/Assigned from existing dated orders and
released reservations; running and terminal requests retain their stages. Back up
the database and matching filestore first. The executable isolated migration
acceptance and complete workflow reproduction are in ACCEPTANCE_RUNBOOK.md.

Current RC readiness and outstanding gates: [RELEASE_READINESS_1_8_1_AR.md](RELEASE_READINESS_1_8_1_AR.md). The 2026-12-16 local development upgrade retained the catalog, six demo assets and all four existing request states. Its private backup `pre-1.8.1-20261216` includes database, matching filestore and configuration. Restore all three with the matching previous code for rollback; this is not an executed Odoo.sh deployment.

Current approval/setup changes and evidence: [REVIEW_1_8_2_AR.md](REVIEW_1_8_2_AR.md).
