# Executed validation — 19.0.1.5.1

Executed 2026-12-12 using the existing Python 3.12/PostgreSQL 17/Odoo 19 runtime.
The latest inspected 19.0 base has exactly the preceding 1.5 source tree; no native
core changes are included in this increment.

| Check | Actual result | Evidence |
|---|---|---|
| All nine addon upgrade/regression tests on final backend, XML and workflow code | PASS: 98 executed, zero failures/errors, 21:06:40 UTC | `evidence/review-1.5.1/module-upgrade-tests98.log.gz` |
| Seven new workspace tests | PASS: isolation, repeated generation, regular administrator without sudo, denial to unauthorized roles, immutable owner/company, archive/restore including active demo context, rollback on provider failure, drafts without invoices/stock or fake users | included in 98-test suite; targeted run also retained |
| Live requested sample creation | PASS: separate company, six equipment, three sites, four requests, two transfers, six meters/categories, six draft capacities, one inspection/template and one draft warranty/supplier | `generated-data.json`; initial company unchanged |
| Actual list-header Generate button | PASS: existing workspace reopened without duplicates | `ui-check.json` |
| Arabic browser | PASS: RTL, actual six equipment/four requests, native registered dashboard, current DEMO company in header, desktop/390px phone, no horizontal overflow/JS errors | four screenshots and `ui-check.json` |
| Archive/restore in browser | PASS: company returned to active; all training records retained | same UI result |
| Arabic naming and placement | PASS: native catalog import verified menu names; category/location menus placed under Equipment | `naming-check.json`, `ARABIC_NAMING_MAP.json` |
| Fresh install / independent booking race on GitHub | Consult final PR workflow for its exact head result | not inferred from local upgrade results |
| Enterprise/Odoo.sh, human Arabic/legal/accounting/field UAT | BLOCKED or NOT EXECUTED | same licensed-source and acceptance limits as requirements comparison |

The first browser run exposed Odoo 19 active-company precedence; drill-downs now
use its native company API and registered app actions with a reload. A subsequent
run exposed archival from the currently active demo-company context; the action
now changes to the protected source-company context before archiving and returning.
A regression and successful UI retest cover that case. An early browser selector
also counted Kanban layout ghosts; it now counts actual DEMO records. Earlier
failed attempts are not reported as successful evidence. New XML uses a native
server action for the list-header factory, avoiding a row-ID/model-method mismatch.

No fake approvals, operating durations, posted accounting entries, stock movements,
operator credentials or cross-company equipment records were generated. The existing
XML demo records remain available only through standard demo-enabled installation.
Current generation is explicit; no module update automatically seeds production.
