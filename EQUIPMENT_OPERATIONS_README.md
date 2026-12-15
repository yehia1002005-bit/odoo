# Equipment Operations Management / إدارة وتشغيل المعدات

Developer and maintainer: **Yahya alnajjar** · [y.alnajjar@outlook.sa](mailto:y.alnajjar@outlook.sa).

Development release **19.0.1.8.0**, based on verified Odoo 19 commit
`7fabfabc8b1a565bd10a11474e8576019e444f75`.
Use branch **feature/equipment-release-acceptance-19**, targeting **19.0**.
The repository default branch targets Odoo 20.

Nine optional core/bridge addons extend native Maintenance equipment. The operation
order connects dispatch, qualified operators, controlled timers/meters, productivity,
fuel/stock, inspections, maintenance, rental/services, billing and operational costs.
Eleven dashboard perspectives and thirteen native reports retain the Arabic/English
industrial visual identity. Financial authority remains native Odoo Accounting.

Version 1.8 adds the explicit Assigned request stage with non-destructive migration,
fixes service invoice posting for a separate accountant without commercial-field access,
and prevents mismatched service units. Reproducible isolated acceptance covers the full
request-to-posted-invoice cycle, security denials, responsive Arabic UI and financial restore. See the [current model/acceptance review](docs/equipment_operations/REVIEW_1_8_AR.md)
and [requirements comparison](docs/equipment_operations/MASTER_REQUIREMENTS_REVIEW_AR.md).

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

Fresh installation on the verified Odoo 19 base passed **114 automated tests**.
Seven transaction races, 23 HTTP security cases, thirteen Arabic PDFs, responsive UI,
and a 5,000-equipment / ten-user workload plus financial/filestore restore passed locally.
Exact current and historical validation boundaries are in
[REVIEW_1_8_AR.md](docs/equipment_operations/REVIEW_1_8_AR.md).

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

Version 1.5.1 adds administrator-operated isolated sample data: see
[Arabic demonstration guide](docs/equipment_operations/DEMO_DATA_AR.md).
The generator preserves real approval and accounting workflows.

A repeat-safe bilingual company reference catalog is available in
[master-data setup](docs/equipment_operations/MASTER_DATA_SETUP_AR.md). It preserves
local edits and keeps unverified site/service templates inactive.
