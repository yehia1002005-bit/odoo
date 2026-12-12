# Test scenarios

Automated Odoo suites (27 tests after transfer additions):

- Foundation (5): required equipment setup; controlled status/deletion; chronological
  immutable readings including backdated neighbors; role rejection; company/site isolation.
- Dispatch (5): approve/request/order/start; own-approval/default injection rejection;
  equipment and operator conflict/cancellation; unready equipment/maintenance/expiry;
  immutable assignment and server permissions.
- Execution (4): real restricted operator timer lifecycle and independent approval;
  metering/downtime; overlapping actual execution; forged timestamps/state/segments.
- Transfers (1): transit service block and independent receipt/site history.
- Fuel (2): approved native issue of 20 litres, repeated transfer idempotency and
  no fabricated consumption; unassigned equipment reference rejection.
- Inspection (2): critical failure → native maintenance → closed repair → safety
  release → dispatch; incomplete/forged/submitted checklist protection.
- Commercial (2): approved hours → native posted invoice, repeated billing rejection,
  company-currency dashboard revenue; internal operation cannot generate service sale.
- Cost (2): actual source must be posted; allocation cap/reversal and no extra journal;
  restricted-user financial access rejection.
- Dashboard (1): missing capacity gives undefined ratio; approved capacity produces
  50% utilization/availability from real 2-hour execution and drill-down source.
- HR / Project / Fleet (3): employee/user identity; task belongs to project and no
  machine-to-human auto timesheets; canonical unique native vehicle association.

Additional standalone tests use committed independent transactions on disposable
PostgreSQL databases to expose races that TransactionCase cannot model. Browser
smoke tests authenticate, render Arabic RTL at desktop/phone widths, verify layout
and execute server-backed equipment status actions. A failed browser run is not a pass.

Release checks: fresh DB installation; upgrade retaining fixture identity/data;
Python/XML/manifest parsing; PO syntax; security-pattern sweep; ZIP integrity/read-back.
GitHub workflow is provided but its remote run must be reported separately from local runs.
Licensed Enterprise, Odoo.sh deployment, sustained load, incident management and
contract edge cases need the remaining acceptance scenarios in SCOPE_AND_RISKS.md.


## Completion regression cases

- Different category/output units remain on separate request lines and work orders.
- Sequential approval snapshots retain cycles and require different designated actors.
- Independent approved rosters cover assignment periods; overlapping/canceled reserved
  shifts and request-wide peak quantity excess are rejected.
- Actual overtime remains recorded; independent exception approval gates submission.
- Raw readings survive correction and replacement; replacement carries remaining
  maintenance threshold and cannot reset due work.
- Native fuel partial/backorder/return/return-of-return net quantities reconcile and
  cannot exceed authorization/source caps. Stock handling links create no duplicate move.
- Certificates cover the entire site-local assignment; expiry alerts are idempotent;
  critical incidents/failures block until independent corrective release.
- Rental segments clip contract boundaries; confirmed sales accept later approved
  shifts; native invoice/credit net quantities cannot exceed approved source evidence.
- Currency remainders reconcile exactly; allocation/capital/cash sources are capped;
  coverage changes invalidate ROI/payback certification; executive read cannot approve.
- Parent-site scope includes children but excludes unrelated sites/foreign companies.
- Live dispatch/productivity/energy drill-downs match ORM; unit totals remain separate;
  activity filters disable incomparable equipment capacity/financial ratios.
- Native authenticated Arabic PDF routes, one-page A6 label, decoded QR payload and
  record navigation; cross-company report access rejected.
- All nine perspective forms render; RTL/LTR, desktop/tablet/phone, keyboard, reduced
  motion, theme/financial isolation and zero browser exceptions are checked.

Evidence and exact executed results are in TEST_RESULTS.md. Enterprise/Odoo.sh,
sustained production concurrency and disaster recovery remain separate unexecuted gates.
