# Scope, acceptance and remaining risks

This is a working **development release**, not a declaration that every item of the
master specification has passed final enterprise acceptance. All implemented flows
have source code, ACL/rules, server constraints and executable tests; unimplemented
metrics are not rendered as invented values. The agent did not invoke a merge or deployment. Initial PR #1 was merged externally during development; final delivery updates are submitted independently.

| Area | Implemented | Remaining acceptance / functionality |
|---|---|---|
| Equipment master | Native register, category Properties, companies/sites, ownership, codes, image, capacity, state history, meters, handovers | QR scanning, full acquisition/asset book value and all requested commercial/technical fields |
| Requests/dispatch | Independent approval, multi-order/multi-equipment/operator assignments, calendar/list, concurrent conflict controls, qualifications/maintenance/site checks | Multi-category request lines, resource recommendation engine, configurable approval tiers/limits, native Enterprise Gantt/Planning |
| Execution | Operator timers, productive/waiting/downtime segments, quantities/trips, actual overlap, immutable metering, supervisor approval and partial request continuation | Formal roster/shift calendars, offline operation, nonproductive timer UI, documented numeric reading correction workflow, late/overtime exception approvals |
| Fuel/energy | Native authorized stock issues, measured burn/electricity/battery quantities, unique evidence, comparable rate/variance and alert | Net returns reconciliation, battery lifecycle, configurable multi-level fuel policy and purchase orchestration |
| Safety/maintenance | Checklist snapshots, immediate critical block, native corrective request and documented release | Incidents/injuries, insurance/certificate expiry, condition/meter-triggered maintenance engine, operating-hour MTBF/MTTR |
| Commercial/rental | Approved log allocation, native quotation/invoice/posting, no repeated log billing, PO rental fields and native vendor-bill dimensions | Rental settlement/overage engine, partial-log billing, canceled allocation correction, day/week/month pricing calculators and extra-work approval |
| Finance | Estimates/standards separate, posted source allocation cap/rounding/reversal, native analytic distribution, external revenue and allocated result | Automated allocation rules, full asset/payroll sourcing, ROI/payback/break-even and complete cost-coverage reconciliation |
| Dashboards | Actual live counts/hours/capacity-based ratios, company/site/equipment/period filters, source drill-down, native Pivot/Graph, finance role isolation | All nine specialized executive dashboards, customer/operator/project filters on overview, service-level/MTBF metrics |
| Security | Capability roles, independent actors, company/site restrictions, approved-record freeze, audit chatter | Full 18 independent job-title roles, configurable branch-level approval matrix and external immutable audit archive |
| Tests/release | Fresh Odoo 19 install, full local suite, persisted-data upgrade, real transaction races, RTL/mobile smoke, CI definition, ZIP | Licensed Enterprise/Odoo.sh execution, remote CI result, sustained multi-user/load and every master-spec acceptance scenario |

## Technical and accounting limits

- Tested native Odoo source is the exact 19.0 SHA in 01_analysis.md, Python 3.12.14,
  PostgreSQL 16.2. The connected repository defaults to 20.0; use the 19.0-based
  feature branch. Native Enterprise extensions have not been certified by local tests.
- Empty allowed-sites means all permitted-company sites. Assign explicit scopes for
  restricted personnel. Central handover managers require access to relevant sites.
- Daily capacity must be approved completely for the chosen equipment/date set.
  Whole shifts are attributed to the operator's local start date; no midnight split.
- Current equipment counts and period hours have different time semantics. Historic
  equipment archiving/location changes need policy review before cross-site analytics.
- Financial result includes approved allocations, not an automatic guarantee that
  every cost is loaded. Expenses remain native posted accounting truth. Negative
  revenue/refunds and zero denominators do not produce a fabricated margin.
- No automated asset, payroll or stock journal duplicates are created. Internal work
  is not recognized as external revenue. Native tax/currency/invoice configuration
  remains a prerequisite for accounting use.
- Partial/canceled commercial allocations currently require retained-document review;
  deleting a sourced sale line to rebill is deliberately rejected.
- Translation coverage is measured in TRANSLATION_COVERAGE.json. Core navigation,
  operating states and key errors are Arabic; remaining technical/help strings retain
  English. Arabic catalogs are not claimed to be 100% translated.
- The inaccessible rental reference returned 404 and was excluded. Other reference
  reviews were source triage, not installation/security certifications.
