# Executed validation — 19.0.1.6.0

Executed 2026-12-13 on the selected development computer: Python 3.12,
PostgreSQL 17, native Odoo 19 and nine custom addons. No native source changes.

| Check | Actual result | Evidence under `evidence/review-1.6/` |
|---|---|---|
| Retained-data module upgrade / regression | PASS: 103 tests, 0 failed, 0 errors; 01:56:23 UTC | `module-upgrade-tests103.log.gz` |
| Fresh database, all nine addons, without demo | PASS: 103 tests, 0 failed, 0 errors; 02:03:38 UTC | `clean-install-tests103.log.gz` |
| Four independent transaction races | PASS: combined equipment/operator, equipment only, operator only, request quota; each exactly one committed reservation and one rejected overlap | `independent-races.log.gz` |
| New card tests | PASS: native earliest open maintenance/archive, technical/business readiness, requester report/finance menu boundary; execution summary and capacity completeness also extended | included in suite |
| Fuel authorization / evidence | PASS: real approved request and done stock issue quantity, restricted root-request site scope despite broader Stock read, operator filter undefined, actor access and derived-field injection denial | included in suite |
| Finance / billing | PASS: posted cost composition, real approved-sale/invoice cohorts, same-line equipment/location intersection, native source actions | included in suite |
| Main development upgrade | PASS: all nine updated, existing DEMO company and original company retained; private pre-1.6 DB/filestore/config backup | runtime upgrade logs/private backup excluded from GitHub/ZIP |
| Arabic menus / live cards | PASS: Fuel and Energy, Financial Management, Billing under Rental/Services, Reports; six existing DEMO assets with live card facts | `ui-check.json`, `equipment-live-cards-ar.png` |
| Arabic dashboard UI | PASS: fuel, finance and billing; RTL, dynamic headings, advanced filters, live source click for each, no JS errors; desktop 1440px, phone 390px, tablet 768px, no final horizontal overflow | `ui-check.json`, screenshots, `executed-ui-check.py` |
| Custom catalog coverage | PASS: 2,464/2,464 source entries have Arabic translations; not a human translation-quality approval | `TRANSLATION_COVERAGE.json` |
| Python/XML/JavaScript/static diff checks | PASS | CI commands and local execution |
| GitHub fresh-install/race workflow | See the new PR's exact head workflow result; local results above are independent | GitHub Actions |
| All thirteen Arabic PDFs on this increment | NOT EXECUTED; report contracts/selected Arabic QWeb HTML are covered by automated tests; earlier PDF evidence remains historical | previous reports retain execution dates |
| Licensed Enterprise bridges / Odoo.sh staging | BLOCKED: no licensed source/project connection available; Enterprise repository returned 404 for both connected accounts | requirements comparison / risks |
| Independent security audit, customer accounting/legal/Arabic/field acceptance and representative sustained production load | NOT EXECUTED in this increment | not inferred from automated tests |

The first workspace regression run exposed an operator-identity guard overridden by
an added duplicate method; guards were merged into the original create/write methods
and the successful 103-test run covers that path. Initial UI navigation exposed
window actions from direct model RPCs lacking the `views` array required by Odoo's
action service; the shared component now normalizes those actions, and actual browser
source clicks pass. A billing-title selector was corrected to the actual Arabic
wording. Tablet assertions now wait for the native responsive layout after resize;
final captures and checks pass. Earlier failing attempts are not passing evidence.

The main DEMO company's figures legitimately remain zero or undefined because its
fixtures are drafts. Positive accounting and stock scenarios ran in isolated test
databases; no fabricated main-company postings, approvals or operating hours were
created to decorate the dashboard. This is a development release, not complete
Enterprise/Odoo.sh or production acceptance.
