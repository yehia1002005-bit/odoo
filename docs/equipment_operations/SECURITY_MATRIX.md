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

The explicit job groups below implement the requested roles through reusable
capabilities. Sequential request tiers use company/site/operation/resource/hour
thresholds and designated groups, with different independent actors per tier.
Monetary procurement approvals remain native/business policy. Native Warehouse,
Maintenance and Accounting roles remain authoritative.


## Explicit job-role mapping (completion update)

| Job | Group / capability | Boundary |
|---|---|---|
| Requester | core.group_requester | Own requests; no approval |
| Operator | core.group_operator | Assigned execution; cannot self-approve |
| Supervisor | core.group_supervisor | Request/log/roster/exception review |
| Dispatcher | core.group_dispatcher | Reservations and planning |
| Equipment officer | core.group_equipment_officer | Equipment/meters/transfers; no finance grant |
| Fuel officer | fuel.group_fuel_officer | Native authorized stock issue |
| Maintenance officer | inspection.group_maintenance | Managed repair stages and plans |
| Safety officer | inspection.group_safety | Inspections, certificates and incident review |
| Warehouse officer | fuel.group_warehouse_officer | Fuel capability and native Stock user |
| Rental officer | commercial.group_rental_officer | Contracts/service sales, not journal posting |
| Cost accountant | account.group_finance | Approve/reverse operational ledger allocations |
| Accountant | account.group_accountant | Native invoicing and financial viewing |
| Branch manager | core.group_branch_manager | Supervisor within company/site record rules |
| Operations director | core.group_operations_director | Operational management |
| CFO | account.group_cfo | Native accounting manager, cost and approval-policy capability |
| Executive | core.group_executive | Operational/financial read; no cost approval |
| Internal auditor | core.group_internal_auditor | Operational/financial read |
| Application administrator | core.group_application_admin | App configuration and policy editing; financial read |

Prefixes: core=equipment_operations_management, fuel=equipment_operations_fuel,
inspection=equipment_operations_inspection, commercial=equipment_operations_commercial,
account=equipment_operations_account. Technical capability groups remain reusable.
No job role grants the native system-administrator group automatically. Native system
administrators assign allowed companies/sites. Optional bridges add their own roles.

Allowed parent sites include descendants, intersected with company rules. Equipment
summaries and smart-button targets obey source ACLs. Cost links remain inaccessible
to operators even over direct RPC. Commercial queue actions require the commercial
role on the server.

## Version 1.5 additions

Status policy configuration is restricted to operations managers; audit events are
read-only and appended through the documented internal action. Manual transitions
require a manager, a reason and an allowed company-scoped graph edge. Maintenance
officers manage agreement drafts and explicit native maintenance coverage links;
independent managers activate/close agreements. Auditors can read agreement terms
but cannot create links or modify agreements. Ordinary requesters cannot read terms.
Receiving requires independent arrival and acceptance, immutable inspection origin
and reviewed safety evidence. Existing company/site rules apply to the new records.

## Version 1.5.1 demonstration workspace

Generation/archive/restore requires both base.group_system and the equipment
operations manager role, and the workspace must belong to the calling user. Registry
identity, company, owner and generated-record map cannot be retargeted through RPC.
The native list-header server action is system-only and calls the same protected
factory. Generation creates a separate company, ordinary master data and drafts;
it does not create users, fake approvals or financial/stock postings. Archival uses
the protected source-company context and native company controls; data is retained.
Company selection uses Odoo 19's native frontend API and registered app actions.
