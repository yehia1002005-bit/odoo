# Equipment Operations Management — إدارة وتشغيل المعدات

Odoo **19.0** modular development release for equipment operations, built with native
ORM/views/security and tested on PostgreSQL 16.2. This repository defaults to Odoo
20.0: use branch **codex/equipment-operations-19**, based on **19.0**.

The implementation includes a canonical Maintenance equipment register; company/site
controls and handovers; sequential immutable meters; independent request/log approval;
concurrent-safe equipment/operator reservations; operator timers and production logs;
critical inspection blocks and native maintenance; authorized native stock fuel issues;
measured energy consumption; approved-log service sales/native invoices; posted-expense
cost allocation/reversal; native HR/Project/Timesheet/Fleet bridges; and live dashboards.

| Addon | Purpose |
|---|---|
| equipment_operations_management | Standalone application/core and native equipment extension |
| equipment_operations_dashboard | Actual approved execution/capacity KPIs and drill-down |
| equipment_operations_account | Posted cost allocations and company-currency finance overview |
| equipment_operations_commercial | Approved services → native Sales; rental PO/bill dimensions |
| equipment_operations_fuel | Approved native Stock issue and independently measured energy |
| equipment_operations_inspection | Checklist snapshots, critical block, native repair/release |
| equipment_operations_hr | Public employee identity and employee qualification policy |
| equipment_operations_project | Project/task consistency and human timesheet order link |
| equipment_operations_fleet | Unique canonical Fleet vehicle association |

Arabic catalogs, RTL/native responsive screens, demo-only XML, an application icon,
27 behavior/integration tests, independent transaction races and a GitHub CI workflow
are included. No native Odoo source is modified. No external reference addon is a
runtime dependency. No production deployment or merge is part of this release.

**This is a development baseline, not completion of every master-spec requirement.**
See [scope and remaining risks](docs/equipment_operations/SCOPE_AND_RISKS.md), including
unimplemented advanced policies and unexecuted licensed Enterprise/Odoo.sh acceptance.
Do not infer a completed feature from a proposed ERD or an empty financial denominator.

Start with [installation](docs/equipment_operations/INSTALLATION.md),
[Arabic user guide](docs/equipment_operations/USER_GUIDE_AR.md), and
[documentation index](docs/equipment_operations/README.md).

License: LGPL-3 for custom addons. Native Enterprise source is not bundled.
