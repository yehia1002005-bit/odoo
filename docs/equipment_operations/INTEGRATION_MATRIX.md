# Integration and source-of-truth matrix

| Native app | Actual implemented integration | Boundary |
|---|---|---|
| Maintenance | Native equipment/category, corrective/preventive requests, calendar recurrence, meter-triggered plans and dispatch blocks | Spare/service procurement remains native; operating-hour reliability is separate from native day metrics |
| Fleet | Unique vehicle/equipment link and native odometer/unit display | Fleet remains distance source; no silent conversion to engine hours |
| Inventory | Native fuel issues/backorders/returns with lineage/net caps; handling transfer links | Consumption measured separately; handling links create no extra stock moves |
| Purchase | Rental contract settlement clips approved segments and creates one RFQ; dimensions reach native vendor bills | Native approvals, tax/currency and posting remain authoritative; generic-chart acceptance is not customer tax validation |
| Sales | Approved log to one unique sale line; partial native draft reservations/invoices/credits with net caps; cancelled uninvoiced quotation recovery | A cancelled quote is restored with a reason and original allocations, never rebound silently; posted corrections use native credits |
| Accounting | Posted expense/capital/cash allocations and coverage; native service invoice/credit controls; no duplicate journals | Asset book value requires licensed Enterprise bridge |
| Analytic | Native distributions preserved on source expense distributions and individual allocations | Native plan/account configuration required |
| Employees | Optional public work identity and category employee requirement | Payroll/private records never duplicated |
| Project | Request project/task consistency and activity filters | Standard project security; activity filters do not invent equipment capacity denominators |
| Timesheets | Human analytic line can reference order; project must match | Machine hours never auto-create human hours |
| Planning/Gantt | Not declared | Licensed runtime validation needed before implementing native fields/views |
| Spreadsheet | Native spreadsheet.dashboard with approved-log pivots and period filter | Actual browser and data-query checks passed; no sample/fake metrics |
| Documents/Approvals | Chatter attachments and controlled internal approvals remain the current core paths | Licensed interfaces require actual runtime verification |

The source audit was performed on actual 19.0 checkout, including discovery/testing
of the auto-installed stock_maintenance field collision. See 01_analysis.md for hashes,
reference repository licenses and security triage. No reference module code is imported.

## Version 1.5 coverage

Warranty/maintenance agreements reference native `maintenance.request` and use its
`request_date`; no duplicate work order, liability or journal is created. Coverage
limits are descriptive, not automatic bill caps. Duplication and recurrence clear
the association for explicit revalidation. Enterprise-only integrations remain
unimplemented until licensed models and APIs can be tested.
