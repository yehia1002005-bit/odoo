# Current release evidence

See [1.8.1 RC readiness](RELEASE_READINESS_1_8_1_AR.md) and `evidence/release-1.8.1/` for current
results. The phase-by-phase execution below is historical and retains its actual runtime.

# Executed test evidence

Runtime: checked-out Odoo 19.0 at 82f6b4675db56be3328e5450885d823023339017,
Python 3.12.14, local PostgreSQL from pgserver 0.1.4, DB role eq_odoo.
Enterprise sources are not installed. This is NOT an Enterprise/Odoo.sh certification.

## EQ-SP02

- Fresh database eq_test, install with --without-demo, post-install tests: installation succeeded; 5 tests ran; initial result 1 failure (dynamic site rule cache).
- Fixed res.users site assignment invalidation of registry rule cache.
- Upgrade same database, re-run: **0 failed, 0 errors of 5 tests** (2026-12-11 14:49:39 UTC).
- Covered: managed equipment required setup, controlled status, deletion protection,
  immutable sequential meter values including backdated neighbors, role rejection,
  company and site record rules.
- Logs: /workspace/eq-phase2.log (initial), /workspace/eq-phase2-rerun.log (passing).
- Local foundation gate passed. Enterprise and end-to-end mobile acceptance remain open.

## EQ-SP03

- Upgrade and full module suite: **0 failed, 0 errors of 10 tests** at 14:55:04 UTC.
- Covered: independent approval, protected approval through context/defaults,
  request-to-order workflow, reservations, equipment/operator double booking,
  cancellation release, immutable assignment, expired qualifications,
  broken equipment, native open corrective maintenance, server role checks.
- Independent committed PostgreSQL transactions on disposable eq_concurrency:
  first attempt found FK lock-upgrade deadlock; replaced FOR UPDATE with
  FOR NO KEY UPDATE (compatible with FK KEY SHARE), retaining revision updates.
- Re-run on eq_concurrency2: **PASS**. One committed reservation; second transaction
  received serialization failure, retried once, then rejected overlapping reservation.
- Logs: /workspace/eq-phase3-rerun.log and /workspace/eq-concurrency2.log.
- Gantt deliberately not declared without web_gantt Enterprise validation.
  Native Calendar/List/Form dispatch views installed and XML-validated.

## EQ-SP04 (execution subset)

- Initial restricted-operator run: 3 access errors. Fixed source-request read scope
  for assigned operators and status-only elevated equipment writes after server
  authorization. No equipment master write permission was granted to operators.
- Upgrade suite at 15:00:21 UTC: **0 failed, 0 errors of 14 tests**.
- Real restricted operator creates/starts/pauses/resumes/finishes/submits a log;
  independent supervisor approves it and completes the order/request.
- Verified 1.5 productive hours + 0.5 waiting hours over a 2-hour interval,
  quantity 30 and productivity 20 per productive hour; unapproved output excluded.
- Verified downtime classification, start/end immutable meter evidence, actual
  overlap rejection, unauthorized early start, protected timestamps and segments.
- Log: /workspace/eq-phase4-rerun.log. Mobile/RTL rendering and independent shifts
  need further acceptance; this is a tested execution subset, not full phase sign-off.

## EQ-SP05 (stock issue and measured consumption subset)

- Native stock_maintenance auto-install exposed a location_id comodel collision.
  Renamed custom equipment field to operation_location_id; preserved the native
  stock location field and corrected all dependent rules/views/tests.
- Full upgrade suite at 15:05:02 UTC: **0 failed, 0 errors of 16 tests**.
- Actual stock transfer of 20 litres validated through native stock.move._action_done.
  Repeated create-transfer action returns the same picking. No measured-consumption
  record is fabricated from an issue. Missing equipment assignment is rejected.
- Consumption measurements have unique evidence, product/UoM-scoped rates and
  standard-rate alert activities; no accounting entry is created by this addon.
- Log: /workspace/eq-phase5-final.log. Purchase procurement, stock returns/net issue
  reports and battery lifecycle management remain outside this subset.

## EQ-SP06 (inspection and corrective maintenance subset)

- Full upgrade suite at 15:08:21 UTC: **0 failed, 0 errors of 18 tests**.
- A critical brake failure immediately blocks the equipment; dispatch and manual
  return-to-service fail. A native corrective maintenance request is created once.
  Release requires independent safety review, documented correction and completed
  linked maintenance. Reservation succeeds only after release.
- Checklist identity and severity are snapshots; callers cannot forge them or
  edit submitted results. Reported critical failures cannot be overwritten/deleted.
- Log: /workspace/eq-phase6-final.log. Condition-based maintenance, license expiry
  automation, incident/injury management and operating-hour MTBF/MTTR remain open.

## EQ-SP07 (commercial bridge)

- Commercial integration test at 15:12:35 UTC: **0 failed, 0 errors of 2 tests**.
- Approved 2 operating hours become one sale line at 100/hour, then a native
  invoice is posted for 200. Equipment and work order dimensions reach the journal
  line. Repeating preparation returns the same quotation; repeating invoicing
  is rejected by Odoo; altering sourced approved quantity is rejected.
- Internal operation without customer cannot generate external service sales.
- Rentals-in extend native PO lines with equipment, dates, minimum hours and
  fuel/maintenance responsibility; native purchasing/bills remain authoritative.
- Log: /workspace/eq-phase7-rerun.log. Tiered rates, automated rental overage,
  partial-log billing and canceled-allocation correction require later extensions.

## EQ-SP08 (posted cost allocations)

- Posted-cost and commercial suite: **0 failed, 0 errors of 4 tests**.
- A draft journal expense cannot be approved as actual cost. After native posting,
  a 60% share of a 100 expense produces 60 cost without creating any journal.
  Another 50% allocation is rejected; documented reversal frees that share.
- Operator/requester access to financial cost records is rejected by server ACLs.
- Estimates/standards remain separate from posted costs. Actual values use journal
  balance in company currency. Monetary aggregates reject mixed currencies unless
  grouped by currency/company; currency rounding cannot overallocate a source.
- Log: /workspace/eq-phase8-final.log. Enterprise asset book values and automated
  payroll/overhead allocation policies remain deployment-specific extensions.

## EQ-SP09 and native resource bridges

- Full nine-addon suite: **0 failed, 0 errors of 27 tests** at 15:25:29 UTC.
- Dashboard validates real approved 2-hour execution against approved capacity:
  50% utilization/availability; without a complete capacity calendar ratios are undefined.
- HR policy checks active public employee/user/company identity. Project/task mismatch
  is rejected and no human timesheet is fabricated from machine hours. Fleet links
  canonical native records. Native hr_maintenance/stock_maintenance auto-installs coexist.
- Posted invoice line revenue reaches the company-currency financial dashboard.
  Finance uses posted external invoice/refund income and approved expense allocations.

## EQ-SP10 — executed release checks (partial master acceptance)

| Check | Actual result / evidence |
|---|---|
| Clean Odoo 19 DB eq_clean, all nine addons | **27 passed, 0 failed, 0 errors**, 2026-12-11 15:29:46 UTC |
| Upgrade with persisted equipment/site/meter/reading | **27 passed** at 15:40:05; fixture IDs and value 123.125 retained |
| Direct native sale-line role / computed-cost injection hardening | Focused accounting/commercial **4 passed**, 15:43:49 |
| ZIP extracted into separate custom addon path on fresh eq_zip | **27 passed**, 15:48:12; installed paths reference extracted addons |
| Latest remote 19.0 base 811ff755efe4ff55081259dea4964c379bad2012 | All 110 installed modules upgraded; **27 passed**, 15:50:36; persisted fixture retained |
| Two independent equipment-reservation transactions | **PASS**: one commit, other serialization retry then overlap rejection |
| Two independent operator-only transactions, different equipment | **PASS**: one commit, other serialization retry then overlap rejection |
| Arabic desktop/phone browser | **PASS**, RTL, 1440×1080 / 390×844, no root horizontal overflow, no browser exceptions; server-backed broken/available actions verified |
| Synthetic 5,000-equipment register baseline | Batch 2.511 s, dashboard read 0.011 s, count 5,001 verified; one session, not sustained-load SLA |
| Python / manifest / XML / PO / whitespace | Compile, Ruff F checks, nine manifest/dependency data files, XML parsing, duplicate PO validation and git diff check passed |
| ZIP read-back | Nine manifests; CRC and per-file SHA-256 validated; native/Enterprise source excluded |
| GitHub Actions run 48817348089 | **SUCCESS**, source commit 924ee6d1be0b5f6a23b692ee5bb10884551b9396; includes independent transaction check |

Browser screenshots and machine-readable results are in evidence/. Compressed full
logs are retained there; expected serialization errors in race logs are the retry
mechanism, not an unhandled test failure. Arabic KPI card text is separately checked
for its positive translation as well as RTL direction. Production KPIs have no embedded
sample numbers; demo equipment is isolated to the explicit review/demo database.

Local runtime: native Odoo 19.0, Python 3.12.14, PostgreSQL 16.2. Tests on original
82f6b4675db56be3328e5450885d823023339017 and synchronized 811ff755efe4ff55081259dea4964c379bad2012
are distinguished above. Hosted licensed Enterprise/Odoo.sh was **not executed**.
The complete original acceptance list has **not** passed: outstanding features and
unexecuted scenarios are listed in SCOPE_AND_RISKS.md. The agent did not invoke a merge/deployment. Initial PR #1 was merged externally at 15:47:22 UTC into 19.0 (45e1163bbe3689808f370f104d8516d073cc9c4e); final documentation/localization is delivered on a separate follow-up branch.


## 19.0.1.1.0 — visual update regression

Base: remote 19.0 merge commit 486a3879d881311012c9a6333811cfffca34789e.
All checks below ran locally on native Odoo 19, not licensed Enterprise/Odoo.sh.

- Existing complete nine-addon regression suite on eq_clean: **27 passed, 0 failed,
  0 errors**, 2026-12-11 16:16:55 UTC. Focused dashboard drill-down regression after
  routing to the custom views: **1 passed** at 16:21:42.
- Review database addon upgrade and Arabic catalog overwrite: **PASS**, 16:27:02.
- Chromium/Playwright integration: **PASS** on 1440×1080, 834×1194 and 390×844;
  Arabic RTL and English LTR, live ORM counts, native equipment onchange filtering,
  source-record drill-down, equipment cards/profile and no root horizontal overflow.
- Keyboard Enter drill-down, reduced-motion styling, empty approved-hours state and
  undefined capacity ratios: **PASS**. Critical dashboard text and displayed equipment
  state badge contrast each exceeded 4.5:1. This is not a comprehensive WCAG audit.
- Native Contacts screen restores its own theme; restricted operator sees no financial
  section. **0 browser exceptions**. No hardcoded production KPI values were introduced.
- Python/Ruff F, JavaScript syntax, XML/PO parsing and whitespace checks: **PASS**.

Actual screenshots and machine-readable results: evidence/visual-1.1/. Screenshot
records are explicitly DEMO-only workflow fixtures in isolated eq_visual_review.


## Completion increment — EQ-SP03/04 operational controls

- Request category/output lines retain separate units and map work orders to the
  approved source line. Submitted line edits and forged order dimensions are rejected.
- Configurable company/site/type approval tiers snapshot on submission, retain prior
  cycles and enforce sequential, different approvers. No client-side approval bypass.
- Approved operator roster coverage is enforced when enabled on the operation type;
  overlapping shifts and cancellation with active reservations are blocked.
- Meter corrections retain raw immutable values and require a different manager;
  effective readings remain between neighbors and future readings use those bounds.
- Added nonproductive-operation controls and availability recommendations excluding
  current reservations and open/overlapping native maintenance.
- Focused new tests: **6 passed** within the full nine-addon regression suite:
  **33 passed, 0 failed, 0 errors**, 2026-12-11 20:29:47 UTC, eq_clean.
- Evidence: evidence/completion-planning.log.gz. Enterprise Planning/Gantt and
  deployment acceptance remain outside this local result.


## Completion increment — EQ-SP05 native fuel returns

- Actual native stock returns, returns-of-returns and split backorders retain
  authorization lineage. Gross issue, gross return and net delivery are separate;
  measured consumption is never inferred from any of these quantities.
- Source movement return caps, authorization caps and lineage edit protection are
  validated on completion. Category alert thresholds and meter evidence are configurable.
- **5 fuel tests passed, 0 failures, 0 errors**, eq_clean, 2026-12-11. Includes a
  20 L issue / 6 L return / 3 L return-of-return = 17 L net, rejected 21 L overreturn,
  and native 12 + 8 L backorder completion.
- Evidence: evidence/completion-fuel.log.gz.


## Completion increment — EQ-SP06 maintenance, safety and reliability

- Meter thresholds create one native preventive request and advance only when its
  linked native job is completed. Native recurring calendar maintenance remains
  authoritative; its monthly continuation was exercised, not rebuilt.
- Verified insurance/inspection/license requirements cover the complete assignment
  in the site's configured timezone. Renewal activity creation is idempotent.
- Operators report documented failures; repair time, restoration and independent
  recovery approval are separate. Critical incidents block dispatch until safety
  review. Injury details are restricted to safety officers.
- Managed native maintenance stage/archive changes require the maintenance role.
  HR Maintenance's computed ownership required fixed-value elevated fault creation
  after operator/source validation; the reporting operator follows that native job.
- Reliability metrics use approved failure/repair evidence and approved operating
  hours. MTBF is undefined without positive evidenced operating hours/failures;
  MTTR uses completed recorded repairs. Source drill-down was checked.
- Initial install/test attempts exposed an overlong M2M relation name, security file
  ordering and native HR ownership rules; corrected and re-run before phase sign-off.
- Full nine-addon suite: **41 passed, 0 failed, 0 errors**, eq_clean,
  2026-12-11 20:48:49 UTC. Following counter/resource lock hardening: **3 focused
  meter/correction/maintenance tests passed**.
- Evidence: evidence/completion-maintenance.log.gz and completion-meter-lock.log.gz.


## Completion increment — EQ-SP07 rates, progressive shifts and rental settlement

- Company/site/customer/category/date price rules apply snapshots of the price and
  currency. Native currency conversion uses the approved log date. Contract period
  units explicitly define operating hours per unit; calendar-month duration is not
  assumed. Fractional or per-log rounded contract periods are configurable.
- Approved later shifts can append to the same confirmed sale and generate only the
  remaining native invoice quantities. Existing one-log/one-sale-line allocation
  and fixed-work-order charge guards remain in place.
- Independently approved rental-in agreements reject overlaps. Settlements clip
  approved time segments to the exact contract boundary, apply included/overtime/
  waiting/operator terms, and prepare one native RFQ idempotently.
- **7 commercial tests passed**, 0 failures/errors, 2026-12-11 20:59:33 UTC.
  Native vendor bill was posted for the 140 settlement; later service invoice was
  posted for 100 after the original 200 invoice; no additional invoice remained.
- Evidence: evidence/completion-commercial.log.gz.


## Completion increment — EQ-SP08 actual allocation, capital and cash coverage

- Configurable distributions use approved operating/productive hours, distinct work
  orders, approved available capacity hours or explicit equal shares. Positive drivers
  are required. Largest-remainder currency allocation reconciles the source total,
  preserves analytic distribution and creates no additional journal entries.
- Native float precision was exercised: excessively fine decimal metadata changed
  1.0 to 1.0000000000000024. Dimensionless shares now retain raw double precision;
  financial amounts round only in the native company currency and reconcile exactly.
- Capital and cash allocations reference posted asset/cash journal lines, cap each
  source and require independent financial approval. Reversal retains source evidence.
- Contribution/gross/allocated results are distinct. ROI, revenue break-even and
  annualized cash-flow payback require a matching independently attested financial
  coverage snapshot. New/changed financial evidence invalidates certification.
- Service revenue is explicitly classified, excludes disposal/internal charges, and
  follows posted native invoices/credit notes. Posting validates source identity and
  net approved quantity under resource locks, blocking duplicate native invoices.
- Native journal/invoice forms expose equipment dimensions for financial users.
- Full nine-addon regression: **51 passed, 0 failed, 0 errors**, eq_clean,
  2026-12-11 21:30:15 UTC. Includes allocation rounding/reversal, zero drivers, native
  invoice duplication/credit, capital/cash controls, coverage invalidation and ACLs.
- Evidence: evidence/completion-finance.log.gz. Annualized payback is an explicit
  historical cash run-rate estimate, not a forecast or proof of future collections.


## Completion increment — role separation and execution authority

- Added explicit job roles for equipment/branch/operations leadership, executive,
  internal audit, app/policy administration, warehouse, rental, accountant and CFO,
  alongside the existing requester/operator/dispatcher/supervisor/fuel/safety/repair
  and cost roles. Executive financial viewing does not confer allocation approval.
- Approval policy editing is a separate capability; asset officers can manage asset
  records and meters without inheriting financial or commercial approval authority.
- Approved request quantities cap peak simultaneous assignments across work orders.
  Half-open adjacent periods remain valid. Request/resource lock ordering is consistent
  across reservation, timer changes and completion.
- Actual overtime is recorded, while submission and log approval require a separately
  approved exception. No timestamps are fabricated or discarded to fit the plan.
- **55 tests passed**, 0 failures/errors, nine-addon suite, 2026-12-11 21:43:50 UTC.
  Includes a real executive user with financial read/no cost write and a native
  accountant with no equipment role posting an unrelated invoice successfully.
- Evidence: evidence/completion-authority.log.gz.


## Release 19.0.1.2.0 — final local acceptance

- Fresh nine-addon installation: **63 tests, zero failures/errors**, 2026-12-11
  22:23:36 UTC, eq_release_clean. Final update regression: **63 tests, zero
  failures/errors**, 22:38:03 UTC. Both summaries were checked with assert_test_result.py.
- Retained upgrade fixture preserved equipment code, site, 7.5 daily hours and raw
  meter reading 123.125. Evidence: completion-upgrade-preservation.log.gz.
- Four independent-cursor transaction races passed: both resources, equipment only,
  operator only, and request quantity with different equipment/operators. Each committed
  exactly one reservation; the other retried serialization then rejected the conflict.
- Actual Arabic HTML/PDF routes passed for the one-page A6 equipment card and one-page
  work-order report. Native ReportLab QR decoded to the authenticated equipment URL;
  browser navigation opened the correct record. Cross-company report access was rejected.
  Actual PDF testing exposed a QWeb td-widget error, fixed with nested span widgets;
  the expanded HTML regression test passed before final full-suite validation.
- All nine dashboard perspectives rendered with zero browser exceptions. Arabic RTL,
  English LTR, desktop 1440×1080, tablet 834×1194 and phone 390×844 passed without
  document overflow. Real ORM counters, filters/drill-down, keyboard/reduced motion,
  empty ratios, theme isolation and financial role isolation passed.
- All **2,099 / 2,099** exported custom catalog entries have translations. This includes
  shared terms and unchanged symbolic markup; it is catalog completeness, not a claim
  of formal human linguistic certification or Enterprise translation coverage.
- Synthetic benchmark: 5,000 new equipment records, 1 existing / 5,001 total; batch
  creation 1.551 s and dashboard count 0.009 s. This is a single-session local baseline,
  not a sustained multi-user SLA. The benchmark now explicitly rolls back its own
  cursor; an earlier disposable run exposed native cursor-context commit behavior.
- GitHub Actions run **48888250664** succeeded for commit 2ea35b4da813c29042a9727c6adbf6267abd8585
  (fresh install / 63 tests). Final branch checks are reviewed separately after push.
- Local development setup is reproducible with ./scripts/dev setup; the login route
  http://127.0.0.1:8069/web/login returned HTTP 200. The helper retains local data,
  uses private ignored configuration and controls only its own server process.

Evidence: completion-clean-install.log.gz, completion-upgrade-regression.log.gz,
completion-concurrency.log.gz, completion-report-regression.log.gz,
completion-benchmark.log.gz and visual-1.2/ JSON, screenshots and native PDFs.
Licensed Enterprise/Odoo.sh, production-sized soak and recovery acceptance remain
unexecuted and are explicitly listed in SCOPE_AND_RISKS.md.

- Extracted ZIP installation passed on a separate fresh eq_zip12 database: all nine
  equipment addons installed, 110 native/custom modules loaded, no install errors.
  Packaged application files matched the tested working source byte-for-byte.
  Evidence: completion-zip-install.json and completion-zip-install.log.gz.


## 19.0.1.3.0 gap closure

Full nine-addon update regression: **68 tests, zero failures/errors**, eq_clean,
2026-12-12 14:28:07 UTC. Added coverage for partial draft/posted invoice quantities,
cancelled quotation recovery with retained source, local calendar pricing across
28/29/31-day months and DST, ranked equipment capacity/cost preferences, and the
native Spreadsheet live approved-log source without sample data. Native Spreadsheet
was rendered in Chromium with no JavaScript exceptions; an initial render is saved.

Local concurrency/load and recovery: 5,000 synthetic equipment, ten distinct restricted
users and ten concurrent sessions issued **200 successful native HTTP ORM requests**,
zero HTTP errors, 2.861 s total, 0.039 s median / 0.088 s p95. PostgreSQL backup/restore
retained all 5,000 equipment and nine installed addons. Native attachment filestore
recovery returned exact original bytes, and retained meter reading 123.125 was present.
This is a local register workload and restore exercise, not full operational soak or
licensed Enterprise/Odoo.sh acceptance. Disposable databases were removed afterwards.
Evidence: evidence/gap-1.3/load-restore.json and regression.log.gz.

Final 1.3 fresh installation: **71 tests, zero failures/errors**, eq_gap_clean,
2026-12-12 14:53:48 UTC. Includes real operator own-log energy entry/no approval,
completed native stock material transfer linked to maintenance, and a posted native
external-maintenance vendor bill retaining equipment/job dimensions. Initial test
fixtures exposed Odoo 19's removed stock.move.name and required company-specific
maintenance team; fixture setup was corrected and native constraints retained.

Final Spreadsheet browser harness observed two native equipment-log data calls,
including formatted_read_grouping_sets, with zero browser exceptions. See
spreadsheet-browser.json and spreadsheet-rendered.png. The idempotent partial invoice
regression passed separately after retaining its generated invoice reference.

Fractional calendar billing precision was hardened: source quantities and posted net
invoice/credit quantities now use Accounting's Product Unit precision rather than a
coarse stock-unit rounding. A regression rejects 0.4 units billed against 2/24 of a
calendar day even when the product stock unit rounds to one whole unit. Configure
sufficient native quantity precision for fractional calendar contracts.

Final 1.3 regression after precision hardening: **72 tests, zero failures/errors**,
eq_gap_clean, 2026-12-12 15:00:34 UTC. All installed equipment addons were updated
before the run. Evidence: evidence/gap-1.3/final-regression-72.log.gz.

The 1.3 extracted ZIP installed successfully on the separate fresh eq_zip13 database:
all nine equipment addons and 110 native/custom modules loaded. Packaged addon bytes
matched the working source. See gap-1.3/zip-install.json and zip-install.log.gz.
GitHub Actions run 48988882189 succeeded for functional commit
c6dd627dd9a0883c4921f46eb74f022ebfad6ee4 (fresh installation, 72 tests and independent
transaction races). Local login remained HTTP 200 at port 8069.
