# Development release 19.0.1.6.0 — 2026-12-13

Nine custom addons, Odoo 19. Native source is unchanged. This increment addresses
the requested fuel/energy navigation, financial management, billing and dashboard
presentation without claiming completion of blocked Enterprise acceptance.

- Fuel and Energy: dashboard, requests, actual stock issues, measured consumption,
  abnormal comparable consumption and report sources. Physical issues, returns and
  measured consumption remain distinct. Products and units remain separate.
- Financial Management: posted service revenue, equipment/order cost allocations,
  conditional margin, cost distribution by classification, source reconciliation,
  linked customer invoices and supplier bills. Currency is the selected company's.
- Rental and Services / Billing: approved services awaiting quotation, confirmed
  sale lines ready for invoicing, draft/posted invoices and credit notes. Existing
  native Sales partial invoicing and duplicate-quantity controls remain authoritative.
- Reports: operational/productivity/fuel/maintenance/financial navigation to actual
  records and existing bound QWeb reports. No empty placeholder report actions.
- Live equipment cards: authorized active operator/order, approved hours, earliest
  open native maintenance, readiness/critical safety/meter-maintenance alerts and
  month-to-date utilization only with complete daily approved capacity and full
  log access. Scheduling still validates qualification and transaction conflicts.
- Scoped industrial dashboard styling, Arabic dynamic headings, primary/advanced
  filters, explicit missing/unauthorized states and responsive four-card workspaces.
  Model-RPC window actions are normalized for Odoo's native action service.

## Upgrade / rollback

Back up the database, filestore, deployed source and private configuration together.
Upgrade the nine installed addons with `-u`, `--without-demo=True` and
`--i18n-overwrite`; restart Odoo and reload the browser's assets. No automatic
sample-data seeding or invoice/stock creation occurs on upgrade. Development
upgrade preserved the existing isolated demonstration company and source company.

Rollback uses the matching pre-upgrade database **and** filestore with the prior
1.5.1 source; do not downgrade addon code against an upgraded database. The local
private `pre-1.6` backup is deliberately excluded from the release archive.

## Remaining gates

See the actual [test report](TEST_RESULTS_1_6.md),
[Arabic user guide](CONTROL_WORKSPACES_AR.md) and
[44-section comparison](MASTER_REQUIREMENTS_REVIEW_AR.md).
Licensed Enterprise Assets/Payroll/Planning/Gantt/Documents/Approvals bridges,
Odoo.sh staging, customer policy/field/legal/financial UAT and production approval
remain open. There is no production deployment or merge in this task.
