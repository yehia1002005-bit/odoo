# KPI dictionary and reporting rules

Owner is the accountable role, not a hardcoded user. Period filters are inclusive
reporting dates; currency is the selected company currency. Logs are attributed to
the site-local shift-start date, not split automatically across midnight. Current equipment
counts are snapshots, independent of period totals. Refresh timestamp is displayed.
Targets and alert thresholds require business configuration; none are invented.

| KPI | Exact formula / source | Unit; owner | Missing-data behavior |
|---|---|---|---|
| Equipment counts | ORM count of managed active native equipment by current state/company/site | equipment; Operations Manager | Zero is a real count within permitted scope |
| Operating hours | Sum approved closed productive + nonproductive time segments | h; Supervisor | Unapproved/open segments excluded |
| Productive hours | Sum productive closed segments of approved logs | h; Supervisor | No manual hours inferred |
| Waiting / downtime | Separate sums of their closed segment types on approved logs | h; Supervisor | Not treated as productive hours |
| Utilization | Approved operating hours / approved available daily capacity × 100 | %; Operations Manager | Undefined if any selected equipment/day capacity is missing or denominator zero |
| Availability | Approved available daily capacity / planned daily capacity × 100 | %; Operations Manager | Same complete-calendar rule; available cannot exceed planned |
| Productivity (individual log) | Completed quantity / productive hours | request unit/h; Supervisor | `productivity_defined=False` at zero productive hours; no mixed-unit aggregate |
| Fulfilled output | Sum approved log quantities inside one request/order with one fixed output unit | request unit; Supervisor | Not a cross-UoM executive grand total |
| Measured fuel/energy rate | Approved measured quantity / related approved operating hours | product stock unit/h; Fuel Officer | Undefined at zero hours; issue quantity is not substituted for burn |
| Fuel variance | (measured rate / category standard rate − 1) × 100 | %; Fuel Officer | Only same standard product/unit and positive standard; alert activity on excess |
| Allocated posted cost | Sum approved actual allocation shares of posted expense balance | company currency; Cost Accountant | Draft/reversed/unposted sources excluded |
| Cost per operating hour | Allocated posted cost / approved operating hours | company currency/h; Cost Accountant | `cost_per_hour_defined=False` at zero hours; completeness of allocation must be reviewed |
| External revenue | Negative balance sum of posted income lines on customer invoices/refunds tagged to equipment | company currency; Accountant | Internal operational value is excluded |
| Allocated result | External posted revenue − approved allocated posted cost | company currency; Cost Accountant | A partial-allocation result, not automatically a complete net operating profit |
| Allocated margin | Allocated result / positive external posted revenue × 100 | %; Cost Accountant | Undefined with zero/negative revenue |

Native Maintenance MTBF/MTTR retains its native calendar-day definition. The
application's operating-hour reliability, certified financial and service measures
below are separate, with explicit evidence and undefined-denominator rules.

Numeric productivity and quantity aggregation is disabled on heterogeneous report
fields. Cost aggregation rejects mixed currencies without currency/company grouping.
Financial source dates are accounting dates; cost record operational date is separate.
Approved daily capacity is an explicit source plan, never equipment count × guessed hours.


### Implemented operating-hour reliability measures

MTBF = approved operating hours / approved technical failure cases whose local
start date is within the period. It is undefined without positive evidenced hours
and at least one failure. MTTR = full recorded repair hours / completed approved
technical repairs whose local completion date is within the period; zero completed
repairs makes it undefined. Site-local start/completion dates are captured at the
controlled actions. Cross-midnight logs are attributed to their site's start date;
full repair durations are attributed to completion date, not clipped to the window.
Do not add case durations to operating-log downtime again. The dashboard counts
case evidence, not the native Maintenance day-based MTBF/MTTR fields.


### Contract period pricing and rental evidence

Service shift/day/week/month quantities = approved operating hours in one log /
configured contract-period hours. Optional round-up is per approved log, explicitly
contractual; this is not elapsed calendar-day/month arithmetic. Trip service units
use approved trips; fixed charges are capped once per work order. Native pricelists
remain available when no explicit rate rule is applied. Price/currency snapshots
persist when a rule is applied and native FX converts them on the log date.

Rental settlement = base amount + max(0, operating hours - included hours) ×
overhour rate + waiting hours × waiting rate + operator amount. Exact segment
intersections with [contract start, contract end) determine hours, including
cross-boundary shifts. Settlement is a contractual RFQ value; actual financial
cost still comes from the native posted vendor-bill expense, not a duplicate journal.


### Certified financial measures

All amounts use company-currency posted native sources; operational allocations do
not create journals. Contribution = external service revenue - variable allocated
cost; gross result = external service revenue - direct allocated cost; allocated
operating result = revenue - all allocated posted costs. Capital is independently
approved acquisition debit allocation from fixed/noncurrent asset journal lines; it
is not an invented Enterprise asset-register book value. Cash flow is a separately
approved allocation of actual posted cash-account lines, classified operating,
investing or financing; invoice revenue is never substituted for collected cash.

For one selected equipment and reporting scope, an independent completeness review
attests cost/capital/cash coverage, rejects unallocated tagged posted sources and
hashes the exact scope/evidence. Any later change invalidates the certified snapshot.
ROI (%) = allocated operating result / positive invested capital × 100, with positive
external service revenue and current certification. Revenue break-even = fixed
allocated costs / (contribution / revenue), defined only at a positive contribution
ratio and nonnegative fixed costs. Annualized cash payback (years) = invested capital
/ positive period net operating cash flow × inclusive calendar days / 365, under an
explicit constant historical run-rate assumption. These measures are undefined when
coverage or denominators are missing; they are displayed as an em dash. Untagged
shared expenses and cash classification require the independent human attestation.

### Dispatch, productivity and filtered scopes

| Metric | Definition / period | Owner / unit / undefined case |
|---|---|---|
| Awaiting approval | Current submitted requests in authorized company/site/activity scope, independent of selected dates | Dispatcher; requests; zero is a real count |
| Awaiting allocation | Current approved requests with no assignments on their orders | Dispatcher; requests; equipment/operator filters can match only requests already linked to those resources |
| Active / overdue orders | Current running orders; scheduled/running orders whose planned end precedes refresh time | Dispatcher; orders; canceled/completed orders excluded |
| Request completion | Completed/closed requests divided by all requests created within inclusive selected UTC dates × 100 | Operations Director; %; includes draft/rejected/canceled in created cohort; undefined for empty cohort |
| First response | Mean(first noncanceled order actual start − request creation) for started requests in created cohort | Operations Director; hours; unstarted requests excluded, not counted as zero response |
| Schedule adherence | Completed orders with actual end ≤ planned end / completed orders with actual end, whose planned start falls in selected UTC dates × 100 | Supervisor; %; empty completed cohort undefined |
| Category/unit productivity | Approved output sum / approved productive-hour sum within each exact request category and output unit | Supervisor; unit/h; zero productive hours undefined; no grand quantity total |
| Current standard attainment | Actual category/unit output / (productive hours × current category standard) × 100 | Equipment Officer; %; undefined for missing/zero or different-unit benchmark; not a historical standard snapshot |
| Measured energy | Approved measured quantities grouped by exact product and its native unit, scoped by related log's site-local date | Fuel Officer; product unit; issues/returns do not stand in for measured consumption |
| Services awaiting quotation | Approved customer logs in selected activity/date scope with no sourced sale line | Commercial Officer; logs; not a claim that every quoted service has been paid |
| Rental settlements due | Current approved rental contracts whose contractual end has passed | Commercial Officer; contracts; scope uses equipment/site, independent of customer/operator activity |

Current equipment counts remain physical snapshots when activity filters are set.
Customer/operator/project filters apply to operating logs, productivity, service
cohorts and energy evidence. Capacity/reliability/financial panels are suppressed
because activity-filtered hours do not have a comparable equipment-calendar or
financial allocation denominator. Location filters include descendants; company and
record permissions still apply without dashboard sudo aggregation.

Business targets are configured as request-line output, category productivity/fuel
standards, fuel variance thresholds and contractual planned end dates. There is no
invented universal MTBF/ROI/service target. Alerts use those approved/configured
sources; organization-specific executive target thresholds require business UAT.

### Calendar hire and dispatch estimates (1.3)

Calendar day/week/month billing sums elapsed interval intersections divided by each
local calendar period's actual UTC duration. Weeks begin Monday. Month lengths,
leap years and DST are respected. This measures elapsed hire, including pauses and
waiting inside a log, separately from contractual operating-hour units. Approved
logs must describe nonoverlapping hire intervals. Ranked dispatch uses available,
category/site-compatible assets meeting required capacity. Capacity-fit order uses
smallest excess capacity then estimated cost; cost preference uses known lower cost
then capacity fit. Unknown costs sort after known values and are not shown as zero.
These estimates never create accounting entries. Final reservation validation remains
mandatory, including operator qualifications, certificates and due maintenance.

## Version 1.6 workspace cohorts

Fuel submitted/approved cards count current authorized root requests (no period cohort).
Completed issues count done outbound stock moves in selected UTC dates, with root-request
record-rule authorization; returns are separate quantities grouped by product/movement UOM.
Measured abnormal consumption requires an approved log and matching positive product
standard/rate with positive relevant hours. Operator filtering leaves request counters undefined.
Invoice counts are distinct account moves whose **same** tagged journal line matches all
selected dimensions; dates are accounting dates. Ready lines use approved log dates and native
positive `qty_to_invoice` on confirmed Sales. Unauthorized source access yields null.
Cost composition uses the same approved posted cost-allocation domain as the financial total;
shares require positive total and no negative categories. Credits remain signed amounts.
Card month-to-date utilization uses approved hours / approved available capacity, only with
one approved capacity row for every elapsed calendar day and full equipment-log scope.
Missing denominators/coverage are undefined, never successful zero percentages.
