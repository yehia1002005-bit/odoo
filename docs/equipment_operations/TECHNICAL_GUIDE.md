# Developer guide — Odoo 19

Read ARCHITECTURE.md, ERD.md and DATA_DICTIONARY.json. The dictionary is generated
from the installed registry, including fields contributed to native models.

Management owns request/order/assignment/log/meter workflows. Maintenance owns the
equipment and repair jobs; Stock owns movements/returns/backorders; Accounting owns
posted entries; Sales/Purchase own commercial documents. Employees/Fleet/Project own
their identities. Human timesheets and equipment intervals are distinct sources.

Dashboard is a shared internal dependency for Fuel, Inspection, Accounting and Project.
Fuel and handling links share one addon because both require native Stock. The core
does not require Sales, Stock, Accounting, HR or Project. All integrations use ORM
inheritance and company checks; no native application source patches are required.

## Workflow contracts

- Public actions check server roles, access, state and independent actors. Direct
  writes to protected identity/state/evidence fields are rejected. `_workflow_write`
  remains private. UI visibility is not an authorization boundary.
- `_lock()` uses ordered `FOR NO KEY UPDATE` and a technical revision update. This
  forces stale repeatable-read transactions to retry before validating reservations.
  Native service retry remains authoritative. Request quota locks precede resources.
- Intervals are half-open `[start,end)`. Actual overruns are retained; independent
  overtime approval is required before submission/approval. Never alter timestamps
  to make actual execution fit the plan.
- Raw readings remain immutable. Corrections affect effective values. Replacement
  uses a private identity token and independent approval, retains the old meter and
  carries remaining/due maintenance into a new linked plan.
- Price snapshots, sourced sale lines and posted service dimensions/quantities are
  protected. Net posted invoice-minus-credit quantities cannot exceed approved logs.
  Use native credits and retained reversals; do not delete evidence or post extra journals.
- Smart-button targets use a private extensible model/field allowlist and target ACL
  checks. Optional bridges add only their supported links and views.

## Analytics contracts

Use `_log_period_domain` for activity-filtered operating evidence and `_period_domain`
for equipment source/calendar scope. Activity filters suppress finance/reliability/
capacity panels. JSON rows preserve category/unit or product/unit identity. Use the
source actions for drill-down. Never aggregate heterogeneous quantities.

Finance uses company-currency posted sources. Distribution preserves native analytic
distribution and allocates currency remainders deterministically. Coverage signatures
include sources/amounts/account types. Changes invalidate independent certification.
KPI_DICTIONARY.md defines periods, denominators and undefined cases.

## Verification and packaging

GitHub CI installs full requirements on Python 3.12/PostgreSQL 16, installs/tests all
nine addons and rejects missing summaries or fewer than 72 tests. Independent cursor
races cover equipment, operator and request quotas. Use `assert_test_result.py`, not
only a process exit code.

`visual_smoke.cjs` and `report_smoke.cjs` use isolated review settings outside Git,
Playwright and Chromium. Native PDFs require patched-Qt wkhtmltopdf. QR decoding uses
developer-only zxing-cpp/Pillow. The application renderer is listed separately in
requirements-equipment-operations.txt.

Run `export_metadata.py` then `generate_arabic.py`. Terminology comes from native LGPL
catalogs and ar_terms.json/ar_completion.json/ar_validation.json. Check placeholders,
markup and actual Arabic rendering. `build_release.py` reads back the ZIP, validates
nine manifests and checks each file's SHA-256. Test the extracted addons separately.

Back up staging before updating all installed addons together. Verify retained data.
Commercial's post-migration backfills only older source-log service classifications.
On custom-only Odoo.sh, copy addon folders and ZIP requirements, not the native Odoo
tree. Verify actual licensed model/field names before Enterprise Assets/Planning/Gantt/
Approvals/Documents/Spreadsheet bridges. Complete staging acceptance before any
explicitly authorized production merge/deployment.

The 1.3 recommendation rows are temporary ranked suggestions; final reservation
checks remain authoritative. Partial billing holds the parent order/log revisions,
uses native sale/invoice preparation and records its generated invoice id for
idempotency. Cancelled quotations are restored only with a reason and without live
invoices; source allocations are retained. Local calendar bases and contract-hour
bases are distinct. The native Spreadsheet workbook uses approved-log data only.
