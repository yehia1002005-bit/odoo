# 19.0.1.4.0 — Controlled Arabic reporting and operational reminders

Added eleven native QWeb reports to the existing equipment card and work order:
operation request, daily log, productivity, transfer, fuel issue, measured energy,
inspection, breakdown/downtime, equipment cost, profitability and executive performance.
Print actions bind to their actual source records. The shared renderer checks record
and field access, preserves native relational names and currency/date formatting,
and displays undefined ratios as a dash. It performs no cross-unit/currency totals,
creates no journal entries, and uses no sudo. Financial print actions require the
financial viewer role in addition to underlying source permissions.

Added operations-management and cost-accounting perspectives using existing live
aggregations. Cost navigation remains restricted to financial viewers.
Added a daily qualification-expiry activity job (30-day lookahead). It ignores
inactive operators and avoids duplicate pending reminders for the same expiry.

Upgrade all installed equipment addons together using -u. No destructive schema or
record replacement is included. Retain an Odoo.sh database/filestore backup and
restore it with its matching code on rollback; never downgrade a database merely
by changing manifests. No Enterprise source is bundled. Source/deployment acceptance
limits are in MASTER_REQUIREMENTS_REVIEW_AR.md.
