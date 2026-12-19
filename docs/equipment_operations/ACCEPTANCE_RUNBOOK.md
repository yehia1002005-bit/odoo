# Reproduce 1.8.2 isolated acceptance

Run from the matching Odoo 19 source with all nine equipment addons installed and
updated to 19.0.1.8.2. Use Python 3.12, PostgreSQL, native Odoo dependencies, patched-Qt
wkhtmltopdf and the installed `rtlcss` binary on the server's PATH. Browser QA additionally
needs Playwright/Chromium; optional static scanning uses a separate Bandit environment.
These QA packages are not new production addon requirements.

`PRIVATE_ACCEPTANCE_CONFIG` must select a **disposable** database named
`equipment_acceptance*` or `eq_accept*`, its own filestore/database filter and HTTP
port, with cron disabled and mail disabled. Keep it mode 0600 and outside Git.
Never use a production database or the operational `equipment_operations` instance.
Set the shell variables below to private absolute paths; do not print their contents.

1. Install/upgrade all nine addons with `--without-demo --test-enable` and all module
   tags. `assert_test_result.py LOG 131` verifies that tests actually executed. Run
   the seven independent transactions listed in the GitHub workflow on a disposable
   clone. Clean-install/upgrade results are separate evidence, not a substituted count.
2. On a fresh disposable acceptance database, create the controlled positive fixtures:

   ```bash
   PYTHONPATH=. python scripts/equipment_operations/seed_acceptance.py \
     -c "$PRIVATE_ACCEPTANCE_CONFIG" --reference-profile --settings-out "$PRIVATE_FIXTURE_SETTINGS" \
     --output-dir "$EVIDENCE_DIR"
   ```

   This configures a generic native chart and a test country, creates synthetic role
   users with random private passwords, executes independent two-tier approval and
   the operational/stock/billing/expense cycle, and commits only in that disposable
   database. It refuses an existing fixture. No customer tax or safety acceptance is
   implied. Private settings contain credentials/IDs and must never be published.
3. Start that database's dedicated HTTP server. Verify `rtlcss` and wkhtmltopdf are
   discoverable in **the server process's** PATH. Use its local URL as `$QA_URL`:

   ```bash
   python scripts/equipment_operations/security_http_smoke.py \
     --settings "$PRIVATE_FIXTURE_SETTINGS" --url "$QA_URL" \
     --output "$EVIDENCE_DIR/security-http.json"
   python scripts/equipment_operations/report_acceptance.py \
     --settings "$PRIVATE_FIXTURE_SETTINGS" --url "$QA_URL" \
     --output-dir "$EVIDENCE_DIR/reports"
   python scripts/equipment_operations/acceptance_ui.py \
     --settings "$PRIVATE_FIXTURE_SETTINGS" --url "$QA_URL" \
     --output-dir "$EVIDENCE_DIR/ui"
   PYTHONPATH=. python scripts/equipment_operations/check_request_migration.py \
     -c "$PRIVATE_ACCEPTANCE_CONFIG" --settings "$PRIVATE_FIXTURE_SETTINGS" \
     --output "$EVIDENCE_DIR/migration-check.json"
   ```

   The security test deliberately attempts denied actions and creates a billing wizard;
   it verifies invoices and approved source records are unchanged. The migration probe
   invokes the real migration and rolls back. UI checks use separate application-role
   sessions, actual source values and responsive viewports. Review the generated PDFs
   visually; screenshots and automated checks are not human customer sign-off.
4. Stop **only that disposable template's HTTP server**, leaving PostgreSQL running.
   Ensure at least 512 MiB free disk (more for realistic data). No sessions may remain
   connected to the template. Run the current workload/restore drill:

   ```bash
   PYTHONPATH=. python scripts/equipment_operations/load_smoke.py \
     -c "$PRIVATE_ACCEPTANCE_CONFIG" --fixture-settings "$PRIVATE_FIXTURE_SETTINGS" \
     --equipment-count 5000 --users 10 --queries-per-user 20 --http-port 8073 \
     --output "$EVIDENCE_DIR/load-restore-finance.json"
   ```

   Matching-version host `pg_dump`/`pg_restore` are required. For a local PostgreSQL
   Docker container, add `--pg-container CONTAINER_NAME`. This option uses the local
   Docker socket and container database user. The script owns random `eq_load_*`
   clones/servers and cleans up only those databases, filestores and temporary dumps;
   it never drops its template or operational database. It checks restored versions,
   dispatch stage, meter/attachment hashes and optional posted financial source totals.
   Results describe these 200 requests, not a full production SLA or soak test.
5. Publish sanitized JSON, logs, PDFs and screenshots only. Retain private fixture
   settings, database/configuration backups and passwords outside the release.
   Record licensed Enterprise/Odoo.sh/customer gates as blocked or unexecuted until
   they run in the appropriate environment; see REVIEW_1_8_AR.md.

For the current job-role sample run `security_role_matrix.py` with the same private
configuration/settings and an output JSON path. It tests six documented boundaries
for eighteen roles and rolls back temporary users. `acceptance_ui.py --language
en_US` tests LTR and restores its isolated actors' preferences; Arabic is the default.
Use `build_release.py --channel rc` for the current candidate. Remaining external
gates and the phase verdict are in RELEASE_READINESS_1_8_1_AR.md.

## Additional 1.8.2 checks

On a disposable database named `eq_approval_race*`, run `test_approval_concurrency.py` once with `EQ_APPROVAL_RACE=same_user` and once with `EQ_APPROVAL_RACE=distinct_users`. Use ordinary actors and retain serialization-retry evidence. Keep this committed-fixture DB separate from the clean reference setup test.

For the Arabic browser scripts, privately prepare an isolated submitted request with two tier snapshots, a setup administrator/review, and meter/reading/correction/replacement fixture IDs. `approval_acceptance.py` clicks the two real approval buttons; `meter_acceptance.py` verifies the source links and automatic request-number display. Credentials must remain in the private fixture settings.

Before upgrade, take database and matching filestore backups. The 1.8.2 pre-migration repairs exact legacy New placeholders with native sequence numbers and one internal audit note each, without outgoing notifications. Real duplicate numbers block the migration for review. Verify states, actual references, financial amounts and all 22 document-number constraints on a restored copy before upgrading the development database. Repeat the upgrade to verify that numbering and notes remain unchanged. See REVIEW_1_8_2_AR.md for executed evidence and remaining gates.
