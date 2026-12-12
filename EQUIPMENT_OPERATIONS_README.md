# Equipment Operations Management / إدارة وتشغيل المعدات

Development release **19.0.1.4.0**, based on Odoo 19. Contains nine optional bridge/core addons.

This increment adds eleven controlled native reports (thirteen total), operations/cost
perspectives and qualification renewal activities. See
[the master requirements review](docs/equipment_operations/MASTER_REQUIREMENTS_REVIEW_AR.md)
for implemented, partial and blocked requirements, and
[release notes](docs/equipment_operations/RELEASE_1_4.md) for behavior and upgrade details.
This is not complete Enterprise/Odoo.sh acceptance or permission to deploy production.


Odoo **19.0.1.4.0** development release: nine installable addons for equipment
operations, native integrations, cost accounting and Arabic/English analytics.
Use **codex/equipment-operations-gap-closure**, based on **19.0**. The repository
default branch targets Odoo 20.

The application extends the native Maintenance equipment register. It includes
multi-category requests/approval tiers; concurrent-safe dispatch; qualified
operators/approved rosters; timers/overtime; protected meters/corrections/replacements;
fuel issues/returns and separate measured energy; inspections/certificates/incidents;
native maintenance; pricing/service invoices/rental settlement; actual expense,
capital and cash allocations; conditional profitability KPIs; and nine dashboard
perspectives using authorized source records.

| Addon | Purpose |
|---|---|
| equipment_operations_management | Standalone core, native register, controlled workflows, security, meters and QR/PDF reports |
| equipment_operations_dashboard | Dispatch, unit-safe productivity, service/capacity KPIs, industrial responsive UI |
| equipment_operations_account | Posted expense distribution, analytics, capital/cash coverage and profitability |
| equipment_operations_commercial | Pricing, services → native Sales/invoices/credits, rental → Purchase/bills |
| equipment_operations_fuel | Stock issues/backorders/returns, measured energy and handling links |
| equipment_operations_inspection | Critical inspections, native maintenance plans, incidents, certificates and reliability |
| equipment_operations_hr | Public employee identity and qualification policy |
| equipment_operations_project | Projects/tasks, human timesheets and activity filters |
| equipment_operations_fleet | Canonical vehicle association and native odometer display |

The 1.3 baseline passed **72 automated tests**; current results and exact execution limits are in TEST_RESULTS_1_4.md. Actual supplementary evidence covers
retained-data upgrade, independent transaction races, RTL/LTR desktop/tablet/phone,
native PDF generation and QR decoding/navigation. See the exact
[test results](docs/equipment_operations/TEST_RESULTS.md).

Start with [installation](docs/equipment_operations/INSTALLATION.md),
[Arabic user guide](docs/equipment_operations/USER_GUIDE_AR.md),
[developer guide](docs/equipment_operations/TECHNICAL_GUIDE.md), and the
[documentation index](docs/equipment_operations/README.md).
The custom-only ZIP includes source, catalogs, demo data, documentation, evidence and
per-file SHA-256 hashes. Native Enterprise source is not redistributed.

Licensed Enterprise/Odoo.sh acceptance and functional limits are explicit in
[scope and risks](docs/equipment_operations/SCOPE_AND_RISKS.md).
No production deployment or production merge is included. Native application code
is unchanged; project requirements add the QR rendering dependency. No reference
repository addon is a runtime dependency. Custom addon license: LGPL-3.

Version 1.3 closes ranked capacity/cost suggestions, partial service invoicing,
documented quotation recovery, real local calendar hire periods, native Spreadsheet,
operator energy recording and native maintenance material/vendor-bill references.
Local ten-user/5,000-asset HTTP load and database/filestore restore evidence is included.
