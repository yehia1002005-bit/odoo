# Odoo.sh development deployment and rollback

Target Odoo **19 Enterprise**. The default GitHub branch is 20.0; do not use it for
this application. The implementation branch is
`feature/equipment-readiness-19`, based on `19.0`.

1. A licensed project owner connects the GitHub repository to the intended Odoo.sh
   project and creates a **development** branch/build using Odoo 19. Record its build
   ID, exact Git SHA, edition and installed Enterprise versions. Do not use Production.
2. Keep custom equipment addon folders on the configured addons path. For a
   custom-only repository, use the release ZIP's addons and requirements.txt;
   do not bundle Community/Enterprise server source. Odoo.sh supplies licensed code.
3. Install all nine modules on a fresh development database. Run custom tests using
   module tags. Distinguish build success from executed tests and inspect the summary.
4. Exercise optional Enterprise integrations only when their implemented bridge and
   matching licensed native modules are available. Planning/Gantt/Assets/Payroll/
   Documents/Approvals are not accepted merely because the native app is installed.
5. In a separate staging build, restore a sanitized backup with matching filestore.
   Take a pre-upgrade backup and record its restore ID. Upgrade all installed
   equipment modules together; verify retained readings, approved documents,
   allocations and invoice/stock links. Test the Arabic print menu and limited roles.
6. Run the acceptance checklist in MASTER_REQUIREMENTS_REVIEW_AR.md, including
   company/site isolation, booking races, financial totals, Arabic typography,
   mobile behavior and representative load. Attach actual build/test evidence.
7. Production requires explicit authorization after these gates pass. This work
   creates no production deployment or merge.

## Rollback

Stop new transactions on the affected staging build. Restore the pre-upgrade
Odoo.sh database **and matching filestore** and select its matching code revision.
Rebuild and verify login, equipment identifiers, approved meter readings and native
financial references. Record restoration time and failures. Changing a manifest
version or reverting Python files alone is not a database rollback. Perform a
staging restore drill before requesting production approval.

Odoo.sh access/build identifiers and licensed integration execution are unavailable
in this Cloud task. These instructions are a runbook, not an executed deployment.

## Current development candidate

Version 19.0.1.8.2 is prepared on `feature/equipment-readiness-19` against
`19.0`. Execute the staging acceptance gates on licensed Odoo.sh before production.
The local results do not close Enterprise integration or Odoo.sh acceptance gates.

See RELEASE_1_6.md for retained-data upgrade/rollback and TEST_RESULTS_1_6.md for the actual local results. The release ZIP contains nine custom addons and no licensed native source.

Run the read-only 1.7 identity/pricing preflight before upgrade. See REVIEW_1_8_AR.md for conflict handling, actual tests and rollback; preserve links and obtain reviewed data corrections instead of automatic merging.

Current RC readiness and outstanding gates: [RELEASE_READINESS_1_8_1_AR.md](RELEASE_READINESS_1_8_1_AR.md). The 2026-12-16 local development upgrade retained the catalog, six demo assets and all four existing request states. Its private backup `pre-1.8.1-20261216` includes database, matching filestore and configuration. Restore all three with the matching previous code for rollback; this is not an executed Odoo.sh deployment.

Current approval/setup changes and evidence: [REVIEW_1_8_2_AR.md](REVIEW_1_8_2_AR.md).
