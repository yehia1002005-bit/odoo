# Scope and remaining acceptance — 19.0.1.8.0

This is a tested development release. Local Odoo 19 acceptance and licensed
Enterprise/Odoo.sh acceptance are separate. No production deployment or agent-initiated
merge occurred. Earlier PRs were merged externally. This increment uses
`feature/equipment-release-acceptance-19`, based on `19.0`.

| Phase | Implemented and locally exercised | Remaining acceptance / scope |
|---|---|---|
| EQ-SP01 Analysis | Five reference source/license reviews, native-model inventory, architecture/ERD | Reference source triage is not installation/security certification; inaccessible rental source excluded |
| EQ-SP02 Foundation | Native Maintenance register, categories/Properties, ownership/use, branch/site hierarchy and descendant access, handovers, immutable readings/corrections/replacement, QR/PDF card, Fleet odometer | Licensed Assets book value/depreciation bridge; category-specific specifications use native Properties |
| EQ-SP03 Operations | Multi-category/unit request lines, independent approval tiers and resource/duration limits, multi-order/resource reservations, current dispatch queues, available equipment suggestions, peak authorized quantity cap | Enterprise Planning/Gantt; suggestions rank compatible available assets by required capacity and estimated dispatch cost, with final reservation checks still authoritative |
| EQ-SP04 Execution | Productive/nonproductive/wait/downtime timers, actual hours/output/trips, approved rosters, qualifications/license expiry, overlap prevention, independent overtime, partial continuation | Business UAT for actual shift/overtime policies; midnight-crossing logs remain attributed to site-local start date |
| EQ-SP05 Fuel | Approved native Stock issues/backorders/returns/net caps, separate evidenced fuel/electricity/battery consumption, variance alerts, handling transfer link | Native replenishment/Purchase setup and organization-specific approval policy UAT |
| EQ-SP06 Safety | Checklist snapshots/critical blocks, native corrective/preventive work, meter plans/replacement carry-over, native calendar recurrence, incidents/injuries, certificates/renewal alerts, failure/recovery, operating-hour MTBF/MTTR | Actual legal certificate/inspection standards and spare/service procurement setup |
| EQ-SP07 Commercial | Customer/site/category/date/currency price rules, hourly/output/trip/fixed/waiting/contract-period pricing, later shifts on confirmed sales, native invoices/credits with net quantity caps, rental terms/settlement/RFQ/vendor bill | Partial invoices now retain draft quantities and enforce remaining approved quantities; uninvoiced cancelled quotations can be restored with reasons while retaining source allocations. Posted corrections remain native credits. |
| EQ-SP08 Finance | Estimates/standards/posted actual separation, rounded distribution drivers, analytics, source caps/reversals, capital/cash allocations, independent coverage, contribution/gross/result, conditional ROI/break-even/annualized payback | Licensed asset/payroll sourcing; classified evidence coverage requires an independent attestation, not an automatic audit of the entire general ledger |
| EQ-SP09 UI/analytics | Industrial visual identity, responsive native cards/forms, Arabic/English, eleven dashboard perspectives with real dispatch/productivity/energy/reliability/commercial/finance panels, filters and source drill-down | Native Spreadsheet is integrated with live approved-hour pivots and a period filter. Final business usability approval remains. |
| EQ-SP10 Verification | Fresh nine-addon install/114 tests, retained-data upgrade, equipment/operator/request-quota transaction races, RTL/LTR desktop/tablet/mobile, actual PDF and QR decode/navigation, CI and custom-only ZIP | A local 5,000-equipment / ten-user / 200-request test and database/filestore restore passed. Licensed Enterprise/Odoo.sh execution, full operational soak and final accounting/business sign-off remain unexecuted. |

## Interpretation and technical limits

- Tested target: native Odoo 19.0, Python 3.12, PostgreSQL 17 locally and 16 in CI. The repository defaults
  to 20.0; use only the 19.0-based project branch.
- Empty allowed-sites permits all sites in allowed companies. Explicit parent sites
  include descendants. Company rules still intersect site rules. Site hierarchy never
  grants another company's access. Handover managers need access to both sites.
- Equipment counts represent current status. Logs use site-local start dates;
  request/order service cohorts use UTC dates. Historic operational locations remain
  in their documents. Archived equipment requires capacity-calendar scope review.
- Customer/operator/project filters apply to logs, productivity and service queues.
  Capacity ratios, reliability and finance panels are suppressed in these activity
  scopes because their calendar/allocations describe equipment resources.
- Productivity is grouped by category and exact unit. Different units/products are
  never combined. Standard attainment uses the current category benchmark, not an
  alleged historical standard. Missing denominators remain undefined.
- Rental days/weeks/months are explicit operating-hour contract units. Settlements
  clip approved time segments to exact boundaries. Fixed service charges occur once
  per work order. Calendar-month lengths are not inferred from operating hours.
- Posted Accounting is financial truth. Allocations create no duplicate journals.
  Internal work and asset disposal are excluded from external service revenue. Native
  account/tax/currency setup remains authoritative.
- ROI and break-even require matching independent coverage evidence and meaningful
  denominators. Annualized cash payback extrapolates historical operating cash; it is
  not a forecast or guarantee of future collection.
- Chatter and retained evidence provide application auditability. An external immutable
  audit archive is outside this release. Arabic catalog counts are measured in
  TRANSLATION_COVERAGE.json; native Enterprise terminology/human review are separate.

## Verified 1.3 closures

Calendar hire bases prorate actual intervals against local day, Monday-start week or
calendar-month boundaries, including real month length/leap years/DST. They are
separate from contractual operating-hour units and include waiting time inside the
hire interval. Multiple logs must represent nonoverlapping hire intervals.
The new estimated dispatch cost is explicitly an operational estimate in equipment
company currency, never a posted financial expense or an automatic accounting entry.
Access to odoo/enterprise was checked through the connected GitHub account and
returned 404; licensed module source and Odoo.sh execution remain unavailable here.

Operator energy entry is now explicitly available on assigned logs, with independent
supervisor approval authority preserved. Native stock transfers can reference a
maintenance job; external maintenance purchase lines pass job/equipment references
to posted native vendor bills. Stock location usage and native valuation determine
the financial effect; these links create no extra journal or duplicate stock move.

## Current 1.5 scope update

See RELEASE_1_5.md and TEST_RESULTS_1_5.md for the current baseline. Configurable
statuses, service coverage and receiving inspection gates are now implemented and
tested locally. Enterprise bridges, Odoo.sh acceptance and customer UAT remain open.
Earlier version-specific counts and evidence below remain historical.

## Current 1.6 scope update

Dedicated fuel, finance and billing workspaces, source libraries, Reports navigation
and live readiness cards are implemented; see RELEASE_1_6.md and TEST_RESULTS_1_6.md.
Fresh installation and upgrade each passed 103 tests. Earlier numeric results remain
historical. Native Enterprise bridge and customer/Odoo.sh acceptance gaps above remain
open; shared dashboard perspectives do not imply installed licensed integrations.

## Current 1.7 acceptance

REVIEW_1_7_AR.md supersedes earlier numeric/current-release summaries: 110 tests on clean install and upgrade, seven independent races, all thirteen Arabic PDFs rendered, and simplified RTL UI verified. Earlier 63/98/103-test and load/restore evidence is historical. Licensed Enterprise bridges and Odoo.sh/customer acceptance remain open.

## Current 1.8 acceptance

REVIEW_1_8_AR.md is the current evidence summary: 114 install/upgrade tests, seven
races, ordinary-role posted billing, 23 HTTP denials/controls, Bandit, all thirteen
Arabic PDFs and 5,000-equipment / ten-user load plus restored financial references.
Explicit Assigned-stage migration preserves links and terminal states. This supersedes
earlier numeric summaries; licensed bridges, Odoo.sh and customer/independent UAT
remain open. Synthetic workload results do not establish a production SLA.

## Current 1.8.1 candidate

RELEASE_READINESS_1_8_1_AR.md is the current phase verdict. Detailed inspection
printing and missing/zero meter presentation are fixed and regression-covered.
The current candidate has 116 clean/upgrade tests, eighteen-role access samples,
configured workflow and English/Arabic UI evidence. Enterprise bridges remain
unimplemented/unverified, and Odoo.sh/customer/independent acceptance remains open.
