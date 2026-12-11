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
