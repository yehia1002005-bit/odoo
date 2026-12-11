# Implemented security matrix

All rows are intersected with allowed companies and site rules. System administrators
manage roles and allowed sites. Empty site list means all permitted-company sites.
`R` read, `C/U` create/update subject to workflow, `A` specific server action.

| Group | Master data | Requests/orders | Own operating logs | Review | Finance |
|---|---|---|---|---|---|
| Requester | R | Own request C/U before submission | R own | None | None |
| Operator | R | R assigned source | C/U own; timers and submit | Submit own inspections | None |
| Dispatcher | R | C/U orders, reserve/schedule/cancel | R scope | No approval role | None |
| Supervisor | R | Dispatcher + approve requests/start/complete | R scope | Approve another operator's log | No cost ledger access |
| Operations Manager | C/U | Supervisor/operator authority | Workflow authority | Handover and capacity approval | Separate finance grant required |
| Auditor | R | R scope | R scope | No transition authority | Separate finance grant required |
| Fuel Officer (optional) | R | R operational references | R | Fuel request C/U; native stock permissions | No cost ledger access |
| Safety Officer (optional) | R | R own/operator context | Own | Review/release inspections; critical failure control | None |
| Commercial Officer (optional) | R | R sources | Commercial preparation only | Native quotes/POs; no operational approval | Native sales/purchase permissions |
| Cost Accountant (optional) | R | R scope via Auditor | R scope | Cost allocation approve/reverse | Native accounting readonly + app cost ledger |

Operations Manager implies operational, fuel, safety and commercial groups when their
bridges are installed. It deliberately does not imply Cost Accountant. Real restricted
operator tests do not use manager authority. The generic System Administrator can
configure any role; this does not make all internal users administrators.

Server checks prohibit self-approval of requests/operating logs/fuel authorizations,
self-review of inspections and self-receipt of dispatched handovers. Approved records
are frozen and retained. Native invoice posting/collection roles remain native.

The original 18 job titles can be mapped administratively to these capability groups;
18 independently configurable approval tiers and monetary approval limits are not
implemented in this release. Warehouse, Maintenance and Accounting retain their native
Odoo groups. A configurable multi-tier approval matrix is an open item, not claimed.
