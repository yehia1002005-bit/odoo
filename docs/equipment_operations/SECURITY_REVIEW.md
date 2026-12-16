# Local source security review

Scope: the nine custom addons, their ACL/rule XML/CSV and all public model actions.
Pattern sweep covers sudo/with_user, raw SQL, eval/exec, public routes/methods, raw HTML,
file I/O and dynamic field access. No custom controllers, user eval, pickle or raw HTML
sinks are introduced. Model logic uses ORM except narrow technical resource locks.

Reviewed elevated cases:

- Conflict/maintenance/critical-defect and active-transfer existence checks: fixed,
  already authorized equipment/operator/source IDs; no hidden record contents returned.
- Operator meter evidence and status writes: fixed fields on the operator's validated
  assignment, after role/state/company/site checks. Operators receive no general master write.
- Expense allocation totals: fixed validated posted source, preventing hidden-site
  allocations from bypassing the cap. No journal values are changed by allocation.
- Financial overview site scope: only current user's administrator-controlled site IDs
  are read elevated; native journal queries retain company restrictions and site filter.
- Raw SQL: fixed tables or SQL.identifier for internal model table names; values
  parameterized. Revision fields only, deterministic NO KEY UPDATE locking. No business
  financial amount/state/identity is updated through SQL.

Default/context-injection checks use `_prepare_create_values`; state transitions and
approval evidence are protected in create/write paths. Final review additionally
protected direct/native sale-line allocation by the application commercial role and
rejected injected computed actual cost/allocation identity. Focused accounting and
commercial tests passed after these changes.

Company/site global rules intersect capability permissions. Financial model ACLs deny
operators/requesters; finance is a separate explicit role. Tests clear caches before
restricted-user actions and exercise actual operator create/start/pause/finish/submit.
Critical severity/failure evidence, time segments, meter readings and approved records
are protected against direct edits/deletes. Chatter is ordinary Odoo audit history.

Residual controls needing wider acceptance: full 18-role/tier/limit matrix, long-running
concurrency/load, licensed Enterprise extensions, external tamper-proof audit retention,
and exceptional commercial/meter correction workflows. This source review is not a
third-party penetration-test or Enterprise security certification.

## Version 1.6 review

Workspace action methods validate transient ownership/read access, model access and role.
Fuel movement scopes use the supported relational `any` subquery on root requests, retaining
site/company request rules even when native Stock access is broader (regression covered).
Billing dimensions intersect on the same journal line, then distinct parent invoices are read
under native Accounting rules. Invoice/bill libraries do not grant accounting permissions.
Derived fuel rate/variance fields reject injected create/write values while retaining the
original operator identity check. Equipment-card safety elevation exposes only a boolean
critical-hold/due threshold; no hidden inspection, incident or employee details are returned.
Full log-access roles and complete daily capacity are mandatory for card utilization.

## 1.7 concurrency and identity

Normalized identity is enforced by native PostgreSQL unique indexes, including concurrent writes.
Order preparation retains request write checks and revision locking. Rate validation locks a
private company revision after ordinary ACL/rule checks; its SQL update changes only that
technical counter and grants no commercial company-write rights. Hidden conflicting rates
are checked for existence only; runtime pricing does not expose hidden prices. No automatic
merge/deletion or posting occurs in migrations. UI aliases are inactive, not deleted.

## 1.8 role separation and executed checks

A positive posting scenario exposed a restricted commercial-field read inside invoice
posting. Posting now derives the unique approved source line from the validated
native invoice's sale lines and uses the immutable approved sale quantity. It grants
no Commercial group, reads no restricted log sale relationship and uses no new sudo.
Tagged service lines must retain the source product unit; native credit/net caps remain.

The final upgrade and clean suites each passed 114 tests. Twenty-three ordinary-role
HTTP authorization/control cases passed, including site/company/context injection,
protected finance/log/state/fuel fields, self-approval, duplicate quantity rejection,
and anonymous/outsider document access. Bandit 1.8.6 scanned 9,436 non-test Python
lines across nine addons: no findings or errors. These are automated application
checks, not independent penetration testing or full 18-role customer certification.
Evidence: `evidence/review-1.8/`; reproduction: ACCEPTANCE_RUNBOOK.md.

## 1.8.1 printing and role verification

Inspection result snapshots enforce record/field access before rendering and use
escaped QWeb output for notes. A regression checks independent documents, escaped
HTML and outsider rejection. The bounded eighteen-job-role sample tests financial
read/create separation, site/company isolation and approved-history protection;
108 checks passed. HTTP authorization adds 23 checks. These are not independent
penetration testing or customer-specific role certification.
