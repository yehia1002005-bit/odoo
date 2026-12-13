# Architecture and developer guide

Target Odoo 19.0. No native source changes. No external OCA/commercial repository runtime dependency.

```mermaid
flowchart TD
  M[equipment_operations_management] --> N[Maintenance / Mail / UoM]
  D[equipment_operations_dashboard] --> M
  A[equipment_operations_account] --> D
  A --> AC[Accounting / Analytic]
  C[equipment_operations_commercial] --> A
  C --> SP[Sales / Purchase]
  F[equipment_operations_fuel] --> D
  F --> ST[Stock]
  I[equipment_operations_inspection] --> D
  H[equipment_operations_hr] --> M
  H --> HR[HR public employee identity]
  P[equipment_operations_project] --> D
  P --> PT[Project / Human Timesheets]
  V[equipment_operations_fleet] --> M
  V --> FL[Fleet]
```

The application is the core, not an empty umbrella plus duplicate core. Accounting
works without Sales/Purchase; heavy bridges are optional. Enterprise Planning,
Assets, Documents and Gantt are not assumed.

## Single sources of truth

Equipment/category: native Maintenance. Technical category variations use native
Properties. Operational sites use `operation_location_id` on equipment; native
`stock_maintenance.location_id` remains a stock location. Native res.company hierarchy
represents companies/branches. Fleet road odometers are not copied into engine hours.
Operators are res.users; the HR bridge exposes only public work identity. Human
timesheets are not generated from machine hours. Actual financial cost allocates
posted journal balances in company currency; no replacement journals are generated.
Stock issue is independent from measured fuel burn or electricity consumption.

## Transactions

UTC datetimes, native timezone rendering. Reporting date is the operating shift's
start date in the operating site's timezone; spanning shifts are reported wholly on that date.
Reservation intervals are half-open [start,end). Resource rows are sorted and locked
with FOR NO KEY UPDATE, followed by a revision increment. Under REPEATABLE READ a
row lock alone can retain a stale snapshot; the increment forces serialization failure
and Odoo's service retry obtains a fresh snapshot. NO KEY UPDATE avoids FK KEY SHARE
upgrade deadlocks. Request quota locks precede order/equipment locks; equipment locks
precede operator locks. Accounting allocations
lock their validated source revision. No business model commits a transaction.

Standalone concurrency tests commit only their own disposable fixture/worker cursors.
Custom RPC integrations must preserve native request retry boundaries.

## Security and extension

Actions check server roles, states, company and record access. Readonly fields and
hidden buttons are UX, not authorization. Default/context injection is checked after
ORM default preparation. `_workflow_write` is private and preserves ORM ACL/rules.
Company and site rules are global restrictions; role rules widen only within them.
Empty allowed-site list means all sites in permitted companies. Site changes invalidate
rule caches. Narrow sudo uses query only existence of hidden conflicts/defects or write
fixed meter/status evidence after authorizing the assigned operator. No arbitrary
user-supplied model/domain/field writes are elevated.

Approved records are frozen. Reversal preserves source/reason. Replacements preserve
old meter readings. Critical checklist results/severity are immutable snapshots.
Chatter tracks business changes; this is application audit history, not cryptographic
archival. Use namespaced fields on native models and test auto-install bridges for
collisions. See DATA_DICTIONARY.json for the actual exported registry schema, and
01_analysis.md for the ERD, process flow, reference audit and architectural decisions.

Since 1.2, the shared dashboard is an internal dependency of the stock, safety,
financial and project bridges. Native Stock handling links share the fuel addon to
avoid unnecessary fragmentation. Parent sites use indexed native parent paths;
descendant access always intersects native company restrictions. Workflow extension
contracts and release commands are in TECHNICAL_GUIDE.md.

## 1.7 model review

No new business entities. Request-line-specific values extend one order factory;
request revision locks serialize repeated planning intent. Case/space-normalized
reference indexes preserve display values and enforce company identity. Pricing scope
validation shares a private revision-lock helper and serializes on a technical company
counter. Runtime ties are rejected; no lowest-record-ID pricing policy remains.
See REVIEW_1_7_AR.md for source ownership, migration and acceptance boundaries.
