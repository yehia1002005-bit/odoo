# Executed verification — 19.0.1.4.0

Environment: Cloud, native Odoo 19, Python 3.12.14, PostgreSQL 17; no Enterprise source.
Base: bbd0bb8e851ba408c7f04377859a87a0648e2e8e. Branch:
feature/equipment-operations-management-19. No production deployment.

| Check | Actual result / evidence |
|---|---|
| Original deployed baseline | 72 passed; retained as historical baseline, not proof of new reports |
| First report increment | 75 passed on isolated clean installation |
| Clean installation with perspectives/reminders | 77 passed, zero failures/errors; evidence/review-1.4/clean-install-77.log.gz |
| Final upgrade/regression including financial-print permission/currency check | 78 passed, zero failures/errors; evidence/review-1.4/upgrade-78.log.gz |
| Actual HTTP Arabic PDF | Request, executive and profitability reports generated and read back as one-page PDFs; titles and explanatory text checked in Arabic; request raster inspected visually for connected Arabic and RTL |
| Report contracts | Installed report/model/field bindings checked; read permission denied to an outsider; financial report denied to a requester without financial field permission |
| Renewal reminders | Two runs create one pending activity for a valid active operator with near expiry |
| Syntax/catalogs | Python/XML/manifests parse; duplicate Arabic msgids merged, uniqueness asserted |
| Other ten PDF reports | Model/field contract or prior-release coverage only; not a claim of fresh PDF render for every report |
| Independent transaction races / load / restore | Prior 1.3 evidence retained; not re-executed for this increment |
| Enterprise / Odoo.sh / business acceptance | Blocked / not executed; connected GitHub access to odoo/enterprise returns 404 |

The final 78-test run is an upgrade run on the clean 77-test candidate database,
with corrected report currency resolution and a new financial-print test. No claim
that an additional clean 78-test installation was run on that final exact code.

During development, the first reminder test incorrectly used inactive OdooBot as its
operator; the fixture was corrected to an active administrator. An attempted real PDF
inside TransactionCase blocked concurrent asset requests and was stopped; real PDF
checks were moved to a running isolated HTTP review server. The HTTP check then
caught default Monetary.currency_field being None and untranslated title/markup
occurrences. The renderer now uses Odoo 19's get_currency_field(), translated report
names, merged catalog occurrences and the exact exported markup source. The final
HTTP PDF checks passed after those fixes. Superseded failures are not reported as
successful test runs.
