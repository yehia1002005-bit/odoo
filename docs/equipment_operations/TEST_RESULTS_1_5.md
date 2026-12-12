# Executed validation — 19.0.1.5.0

Executed 2026-12-12 on Python 3.12.14, PostgreSQL 17 and native Odoo 19
`7fabfabc8b1a565bd10a11474e8576019e444f75`. These results concern the nine
custom addons, not licensed Enterprise acceptance.

| Check | Actual result | Evidence |
|---|---|---|
| Fresh install, all nine addons, final backend code | PASS: 91 tests, zero failures/errors | `evidence/review-1.5/clean-install.log.gz`, completed 20:16:29 UTC |
| Upgrade/regression on current 19.0 base | PASS: 90 tests, zero failures/errors | `base19-regression.log.gz`; final copy=False recurrence guard was subsequently included in fresh-install run |
| New status controls | PASS: reason/graph, protected audit, safety retention, company/access/default injection guards | automated status policy tests |
| Warranty/maintenance controls | PASS: independent approval, frozen evidence, renewal identity, native date coverage, closed links/default injection, auditor restrictions | service agreement tests |
| Receiving controls | PASS: independent arrival/receipt, second-transfer prevention after technical release, immutable requirement, ownership of post-arrival inspection, uniqueness and reservation hold | receiving tests |
| Arabic browser workflows | PASS: actual status wizard hold/release, service agreement desktop/390px phone, pending receipt form, RTL, no JS errors or horizontal phone overflow | `ui-check.json`, five screenshots |
| Existing development database upgrade | PASS: nine modules at 1.5, thirteen report actions, new models; no demo fixtures added | `retained-upgrade.log.gz`, `main-verification.log.gz` |
| Upgraded instance browser | PASS: Arabic dashboard desktop/phone, equipment register, native QR, no JS errors/phone overflow | `upgraded-*` screenshots and JSON |
| Enterprise assets/payroll/Planning/Gantt/Documents/Approvals | BLOCKED: licensed source unavailable; GitHub enterprise repository returns 404 for both connected accounts | no guessed bridge APIs |
| Odoo.sh staging/production acceptance | BLOCKED: no project/branch access available | no production deployment |
| All thirteen PDFs, independent concurrency race, extended load and restore | NOT RE-RUN for 1.5 | prior-version evidence remains in historical reports; it is not relabeled as current validation |
| Human Arabic/financial/legal/field-device UAT | NOT EXECUTED | requires customer acceptance |

During development, a UI check exposed unqualified XML group identifiers hiding a
button; identifiers were corrected and the UI scenario passed. A receiving test
exposed transaction-start create_date semantics: inspection ownership is now
validated at creation after confirmed arrival rather than comparing automatic
create_date timestamps. An access test initially exercised an approved record's
workflow guard before the intended ACL check; the test setup was corrected. The
final clean-install run contains these corrections. Earlier failed logs are not
reported as passing evidence.

The reusable `scripts/equipment_operations/controlled_workflows_smoke.py` checks
isolated test databases and DEMO asset codes before any mutation. Its settings
contain local credentials and must remain outside the repository. Automated tests
also create isolated transactional fixtures. Production dashboard values are never
hard-coded demonstration metrics.

The existing development database contains no operational equipment/orders; its upgrade
check confirms installation/schema and interface continuity, not a representative
production-data migration. The isolated acceptance database contains the DEMO
workflow records used for the screenshots.

Final review found that a second physical transfer could bypass a pending receiving
hold following technical release. The server now locks equipment and rejects that
transfer; the added workflow test passes in the 91-test clean run. The earlier
90-test clean log is retained as `clean-install-90.log.gz`. GitHub run
[49020714016](https://github.com/yehia1002005-bit/odoo/actions/runs/49020714016)
passed syntax, 90 tests and four independent booking race scenarios on predecessor
commit `74a78af5a2ad1dede8f5585615dd98ca9e6fa29c`; the final branch CI is separate.

The final 91-test candidate was reloaded into the development database with all
nine addons updated and catalogs refreshed (`final-upgrade.log.gz`). The final
Arabic dashboard/phone/register/QR checks passed again; `upgraded-*` evidence
reflects this reload. The original pre-1.5 backup remains unchanged.
