# Integration and source-of-truth matrix

| Native app | Actual implemented integration | Boundary |
|---|---|---|
| Maintenance | Canonical equipment/category; native corrective requests from inspections; open corrective/overlapping preventive block | Meter-triggered plan engine remains open |
| Fleet | Unique vehicle/equipment link | Fleet remains distance-odometer source; no silent unit conversion |
| Inventory | Approved fuel request creates native picking; done quantities are issued quantities; over-issue blocked | Native returns/net issue reconciliation remains open |
| Purchase | Equipment rental dimensions on PO lines; equipment reaches vendor bill line | Minimum hours/overage are contract fields, not automatic settlement |
| Sales | Approved log to one unique sale line; native pricing/taxes/invoicing | No partial allocation or canceled-source rebilling workflow |
| Accounting | Equipment/order dimensions on invoice lines; posted expense source allocation; no duplicate journals | Asset book value requires Enterprise bridge |
| Analytic | Native analytic.mixin distribution on cost allocations; standard sale/purchase distributions remain native | Automated multidimensional overhead policy remains open |
| Employees | Optional public work identity and category employee requirement | Payroll/private records never duplicated |
| Project | Request project/task consistency | Standard project security applies |
| Timesheets | Human analytic line can reference order; project must match | Machine hours never auto-create human hours |
| Planning/Gantt | Not declared | Licensed runtime validation needed before implementing native fields/views |
| Documents/Approvals/Enterprise Spreadsheet | Not declared | Chatter attachments, native workflow and Pivot/Graph provide current core paths |

The source audit was performed on actual 19.0 checkout, including discovery/testing
of the auto-installed stock_maintenance field collision. See 01_analysis.md for hashes,
reference repository licenses and security triage. No reference module code is imported.
