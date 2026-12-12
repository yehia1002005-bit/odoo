# 19.0.1.5.0 — configurable business statuses, service coverage and receiving gates

## Equipment status policy

Companies can define translated business status names/codes, allowed next statuses
and a dispatch block. Each policy maps its manual change to an existing technical
state, so safety, reservation and execution checks remain authoritative. Automatic
technical transitions retain the independent business policy: marking broken then
available cannot clear a business dispatch block. Execution-only states still belong
to timers/dispatch, and disposed equipment cannot be revived by a configured graph.
A manager changes policy through a reason-required wizard. Direct write and context
injection are rejected. Policy administrators configure transitions; changing the
safety meaning of a policy already used by equipment is rejected. Company changes
on equipment with a configured policy are prohibited.

The new immutable event table records technical before/after values, business-label
snapshots, time, actor, reason, company/site and an originating model/ID when a single
operational source is supplied. Logs, transfers, inspections, incidents and failures
pass that source. The narrow sudo audit append is justified because operational
users cannot create/edit/delete audit rows. Pre-1.5 history remains in existing
chatter/documents; no synthetic audit history is manufactured.

## Warranties and maintenance agreements

A supplier/equipment/company agreement has a unique reference, coverage period,
terms and contractual monetary ceiling. Drafts require an independent operations
manager's activation. Approved terms and approval evidence are frozen. Closing
requires a reason, retains historical native maintenance references and rejects new
associations. Renewal opens a new draft linked to the original agreement, with the
same equipment/company/supplier/coverage kind and a subsequent period. Expiration
is computed from dates; a daily idempotent activity reminds the approver near expiry.

The native maintenance request_date is the authoritative coverage date. There is
no competing editable operational date or duplicate maintenance work order. A link
must match equipment/company and coverage dates. Completed linked jobs cannot have
their coverage identity/date reassigned. New links require an active agreement even
when injected through defaults. Maintenance officers can manage drafts; internal
auditors have read-only agreement access; ordinary requesters cannot read terms.
The contractual ceiling is descriptive: it is neither a posted expense nor an
implemented vendor-bill spending cap. Purchase/invoice/stock references continue
through existing native maintenance integrations, without new liabilities/journals.

## Receiving inspection

A category can require inspection upon receipt. Dispatch snapshots the requirement,
so a later category toggle cannot remove it. An independent recipient confirms
physical arrival and the actual destination, leaving the transfer pending inspection.
A new handover inspection must match equipment/destination and follow arrival.
It must be independently reviewed, with critical defects resolved through the
existing safety workflow, before an independent recipient completes receipt.
Both candidate recommendations and server reservation validation exclude pending
arrivals even if a safety action restores technical availability. An inspection can
confirm only one transfer. Legacy transfers without the snapshot keep their prior
behavior; no old inspection requirement is invented during upgrade.

## Upgrade and acceptance

Upgrade all nine installed equipment addons together. New history starts with
subsequent transitions; no destructive equipment/financial rewrite is included.
Back up database and matching filestore before upgrade; rollback restores both with
matching code. Enterprise source still returns 404 for the connected account, so
licensed Planning/Gantt, Assets/Payroll, Documents/Approvals and Odoo.sh acceptance
remain blocked. No production deployment or merge is authorized by this release.

## Additional integrity details

Receiving inspections carry an immutable transfer reference assigned only after
arrival, rather than relying on transaction-start create_date timestamps. Native
maintenance duplication/recurrence does not copy the coverage link; a maintenance
officer must explicitly associate coverage. Auditors cannot create coverage links
through native request creation. Policy mutations and transitions serialize on
policy rows; availability counts and drill-downs honor both independent holds.

A pending receiving hold also blocks a second physical transfer after technical
release. This is enforced under the equipment lock, not only by menu visibility.
The final clean-install suite contains 91 passing tests.
