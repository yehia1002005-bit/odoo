# KPI dictionary and reporting rules

Owner is the accountable role, not a hardcoded user. Period filters are inclusive
reporting dates; currency is the selected company currency. Logs are attributed to
the shift-start local date, not split automatically across midnight. Current equipment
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

The native Maintenance MTBF/MTTR fields use native calendar-day definitions and are
not relabeled as operating-hour MTBF/MTTR. The requested operating-hour versions,
ROI, payback, break-even and response/schedule service metrics are not implemented
without the required failure/repair/capital/availability definitions. They are open
requirements, not zeros on a dashboard. See SCOPE_AND_RISKS.md.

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
