# Scope and remaining acceptance — 19.0.1.2.0

This is a tested development release. Local Odoo 19 acceptance and licensed
Enterprise/Odoo.sh acceptance are separate. No production deployment or agent-initiated
merge occurred. Earlier PRs were merged externally. This increment uses
`codex/equipment-operations-release-12`, based on `19.0`.

| Phase | Implemented and locally exercised | Remaining acceptance / scope |
|---|---|---|
| EQ-SP01 Analysis | Five reference source/license reviews, native-model inventory, architecture/ERD | Reference source triage is not installation/security certification; inaccessible rental source excluded |
| EQ-SP02 Foundation | Native Maintenance register, categories/Properties, ownership/use, branch/site hierarchy and descendant access, handovers, immutable readings/corrections/replacement, QR/PDF card, Fleet odometer | Licensed Assets book value/depreciation bridge; category-specific specifications use native Properties |
| EQ-SP03 Operations | Multi-category/unit request lines, independent approval tiers and resource/duration limits, multi-order/resource reservations, current dispatch queues, available equipment suggestions, peak authorized quantity cap | Enterprise Planning/Gantt; ranked capacity/cost optimization beyond compatible available candidates |
| EQ-SP04 Execution | Productive/nonproductive/wait/downtime timers, actual hours/output/trips, approved rosters, qualifications/license expiry, overlap prevention, independent overtime, partial continuation | Business UAT for actual shift/overtime policies; midnight-crossing logs remain attributed to site-local start date |
| EQ-SP05 Fuel | Approved native Stock issues/backorders/returns/net caps, separate evidenced fuel/electricity/battery consumption, variance alerts, handling transfer link | Native replenishment/Purchase setup and organization-specific approval policy UAT |
| EQ-SP06 Safety | Checklist snapshots/critical blocks, native corrective/preventive work, meter plans/replacement carry-over, native calendar recurrence, incidents/injuries, certificates/renewal alerts, failure/recovery, operating-hour MTBF/MTTR | Actual legal certificate/inspection standards and spare/service procurement setup |
| EQ-SP07 Commercial | Customer/site/category/date/currency price rules, hourly/output/trip/fixed/waiting/contract-period pricing, later shifts on confirmed sales, native invoices/credits with net quantity caps, rental terms/settlement/RFQ/vendor bill | Partial-log split billing and canceled quotation reallocation are not implemented; retained-document/native credit procedures apply |
| EQ-SP08 Finance | Estimates/standards/posted actual separation, rounded distribution drivers, analytics, source caps/reversals, capital/cash allocations, independent coverage, contribution/gross/result, conditional ROI/break-even/annualized payback | Licensed asset/payroll sourcing; classified evidence coverage requires an independent attestation, not an automatic audit of the entire general ledger |
| EQ-SP09 UI/analytics | Industrial visual identity, responsive native cards/forms, Arabic/English, nine dashboard perspectives with real dispatch/productivity/energy/reliability/commercial/finance panels, filters and source drill-down | Enterprise Spreadsheet and final business usability approval |
| EQ-SP10 Verification | Fresh nine-addon install/63 tests, retained-data upgrade, equipment/operator/request-quota transaction races, RTL/LTR desktop/tablet/mobile, actual PDF and QR decode/navigation, CI and custom-only ZIP | Licensed Enterprise/Odoo.sh execution, sustained production-sized multi-user soak, disaster recovery and final accounting/business sign-off remain unexecuted |

## Interpretation and technical limits

- Tested target: native Odoo 19.0, Python 3.12, PostgreSQL 16.2. The repository defaults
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
