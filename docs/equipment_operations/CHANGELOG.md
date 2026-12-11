# Changelog

## 19.0.1.0.0 — development release, 2026-12-11

- Audited the five requested references and actual native Odoo 19 source.
- Added the canonical equipment register extension, sites, classifications, meters,
  immutable readings, controlled states and independent handovers.
- Added approved requests, work orders and concurrent-safe resource reservations.
- Added restricted-operator execution, time segmentation and independent approval.
- Added optional native Stock fuel, safety/Maintenance, Sales/Purchase, Accounting,
  HR, Project/Timesheet and Fleet bridges.
- Added real-data dashboard, complete-capacity guards, finance drill-down, Arabic
  catalogs, responsive native views and a scoped navy/orange dashboard theme.
- Added behavior, integration, concurrency, upgrade and browser checks, CI workflow,
  generated data dictionary, user/admin/developer guides and release packaging.
- Fixed two defects found by actual tests: site-rule cache invalidation and FK
  resource lock-upgrade deadlock. Fixed native stock_maintenance location field
  collision through a namespaced operational site field.

This is an initial development baseline. See SCOPE_AND_RISKS.md for requirements
that are not yet implemented or have not received final enterprise acceptance.
