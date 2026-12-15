# Dependencies and licensing

Custom addons: LGPL-3 (see packaged LICENSE). Developer and maintainer: Yahya alnajjar
([y.alnajjar@outlook.sa](mailto:y.alnajjar@outlook.sa)).
No code from the five reference repositories was copied or bundled. Manifest-level
reference licenses and exact hashes are recorded in 01_analysis.md, including mixed
LGPL/AGPL OCA modules. No AGPL external dependency is installed by these addons.

Runtime dependencies are native Odoo 19 addons from each manifest. The core requires
Maintenance, Mail and UoM; optional bridges introduce Stock, Accounting/Analytic,
Sales/Purchase, HR, Project/Human Timesheets and Fleet. Native auto-install modules
are allowed and tested; no Enterprise source is redistributed in the ZIP.

Arabic catalog generation reuses terminology from native Odoo `ar.po` catalogs
(base, mail, web, maintenance, stock, sale, purchase, account, hr, project,
hr_timesheet, fleet, uom, analytic), under their LGPL-3 source licensing. Project-specific
Arabic terms are in scripts/equipment_operations/ar_terms.json, ar_completion.json
and ar_validation.json. No external fonts,
icons, scripts or remote CDN resources are loaded by the custom addons.

Developer-only Cloud verification uses pgserver 0.1.4 (bundled PostgreSQL 16.2),
psycopg2-binary 2.9.9 in lieu of a local libpq build, Playwright with installed Chromium,
rtlcss in a user-owned Node directory, and Odoo's pinned requirements. These are not
new manifest runtime dependencies on Odoo.sh. Python-ldap was omitted locally because
LDAP authentication is outside the tested app flows; CI installs native build packages
and the full repository requirements.

Enterprise edition/module licensing and Odoo.sh subscriptions remain those of Odoo.

Native QR rendering adds **rl-renderPM 4.0.3** (BSD), compatible with Odoo's pinned
ReportLab 4.1.0. requirements-equipment-operations.txt is included by the repository
requirements; the custom-only ZIP supplies it as root requirements.txt. Native
application Python/XML/JS implementation is unchanged.

Actual local PDF checks used upstream **wkhtmltox 0.12.6.1-3 bookworm amd64**, patched
Qt, unpacked in a task-owned directory (LGPL-3, not bundled). Odoo.sh supplies native
PDF infrastructure. QR decode used developer-only zxing-cpp 2.3.0 (Apache-2.0),
NumPy 2.2.6 (BSD-3-Clause) and installed Pillow; none is an app runtime dependency.

Version 1.3 additionally uses the native LGPL-3 spreadsheet_dashboard/spreadsheet
addons for the actual approved-log workbook. No external spreadsheet library or
Enterprise source was imported. Calendar pricing uses Odoo's existing pytz and
python-dateutil dependencies. Load/restore tooling is developer-only and runs solely
against temporary eq_* databases; it does not alter runtime dependencies.
