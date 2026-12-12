# Implemented entity relationships

Native entities are marked NATIVE; helper abstract models and transient dashboard
state are omitted. Detailed fields and selections are exported from the actual registry
in DATA_DICTIONARY.json. Optional bridges add their edges only when installed.

```mermaid
erDiagram
  COMPANY_NATIVE ||--o{ LOCATION : scopes
  CATEGORY_NATIVE ||--o{ EQUIPMENT_NATIVE : classifies
  LOCATION ||--o{ EQUIPMENT_NATIVE : operational_site
  LOCATION o|--o{ LOCATION : contains
  EQUIPMENT_NATIVE ||--o{ METER : has
  METER ||--o{ READING : records
  READING ||--o| READING_CORRECTION : independently_corrects
  METER ||--o{ METER_REPLACEMENT : retains_old_meter
  METER_REPLACEMENT ||--|| METER : creates_new_meter
  METER ||--o{ MAINTENANCE_PLAN : triggers
  MAINTENANCE_PLAN ||--o{ MAINTENANCE_REQUEST_NATIVE : schedules
  USER_NATIVE ||--o{ OPERATOR_SHIFT : approves_availability
  EQUIPMENT_NATIVE ||--o{ TRANSFER : hands_over
  EQUIPMENT_NATIVE ||--o{ CAPACITY : plans_daily
  REQUEST ||--o{ WORK_ORDER : authorizes
  REQUEST ||--o{ REQUEST_LINE : classifies_output
  REQUEST_LINE o|--o{ WORK_ORDER : fixes_category_unit
  APPROVAL_RULE ||--o{ APPROVAL_EVIDENCE : snapshots_tiers
  REQUEST ||--o{ APPROVAL_EVIDENCE : retains_cycles
  WORK_ORDER ||--o{ ASSIGNMENT : dispatches
  EQUIPMENT_NATIVE ||--o{ ASSIGNMENT : reserves
  USER_NATIVE ||--o{ ASSIGNMENT : operates
  USER_NATIVE ||--o{ QUALIFICATION : holds
  CATEGORY_NATIVE ||--o{ QUALIFICATION : qualifies
  ASSIGNMENT ||--o{ OPERATION_LOG : executes
  OPERATION_LOG ||--o{ TIME_SEGMENT : partitions
  OPERATION_LOG ||--o| OVERTIME_AUTHORIZATION : independently_approves
  OPERATION_LOG ||--o{ READING : proves_metering
  EQUIPMENT_NATIVE ||--o{ INSPECTION : inspected
  EQUIPMENT_NATIVE ||--o{ CERTIFICATE : verifies_validity
  EQUIPMENT_NATIVE ||--o{ INCIDENT : reviews_risk
  EQUIPMENT_NATIVE ||--o{ FAILURE_RECOVERY : evidences_repair
  INSPECTION_TEMPLATE ||--o{ TEMPLATE_ITEM : defines
  INSPECTION_TEMPLATE ||--o{ INSPECTION : snapshots
  INSPECTION ||--o{ INSPECTION_RESULT : preserves
  INSPECTION }o--o| MAINTENANCE_REQUEST_NATIVE : corrects
  EQUIPMENT_NATIVE ||--o{ MAINTENANCE_REQUEST_NATIVE : maintains
  WORK_ORDER ||--o{ FUEL_AUTHORIZATION : authorizes
  FUEL_AUTHORIZATION }o--o| STOCK_PICKING_NATIVE : issues
  STOCK_PICKING_NATIVE o|--o{ REQUEST : handles
  FUEL_AUTHORIZATION ||--o{ STOCK_MOVE_NATIVE : validates
  OPERATION_LOG ||--o{ MEASURED_ENERGY : measures
  PRODUCT_NATIVE ||--o{ MEASURED_ENERGY : supplies_unit
  EQUIPMENT_NATIVE ||--o{ COST_ALLOCATION : costs
  WORK_ORDER o|--o{ COST_ALLOCATION : analyzes
  JOURNAL_LINE_NATIVE o|--o{ COST_ALLOCATION : posted_source
  COST_DISTRIBUTION ||--o{ COST_ALLOCATION : apportions
  COST_RULE ||--o{ COST_DISTRIBUTION : drives
  JOURNAL_LINE_NATIVE ||--o{ CAPITAL_ALLOCATION : invests
  JOURNAL_LINE_NATIVE ||--o{ CASH_ALLOCATION : collects_or_pays
  EQUIPMENT_NATIVE ||--o{ COVERAGE_REVIEW : certifies_evidence
  WORK_ORDER ||--o| SALE_ORDER_NATIVE : quotes
  OPERATION_LOG ||--o| SALE_LINE_NATIVE : uniquely_allocates
  SERVICE_RATE o|--o{ OPERATION_LOG : snapshots_price
  RENTAL_IN_CONTRACT ||--o| PURCHASE_ORDER_NATIVE : settles
  EQUIPMENT_NATIVE ||--o{ RENTAL_IN_CONTRACT : rents
  SALE_LINE_NATIVE ||--o{ JOURNAL_LINE_NATIVE : invoices
  EQUIPMENT_NATIVE o|--o{ PURCHASE_LINE_NATIVE : rental_reference
  PURCHASE_LINE_NATIVE ||--o{ JOURNAL_LINE_NATIVE : vendor_bills
  PROJECT_NATIVE o|--o{ REQUEST : operates_for
  TASK_NATIVE o|--o{ REQUEST : performs
  WORK_ORDER o|--o{ HUMAN_TIMESHEET_NATIVE : references
  EMPLOYEE_PUBLIC_NATIVE o|--o{ ASSIGNMENT : identifies
  VEHICLE_NATIVE o|--o| EQUIPMENT_NATIVE : uniquely_links
```

There is no duplicate equipment, employee, vehicle, invoice, purchase order or posted
journal model. Approved expense allocations point to originals rather than generating
second journals. Human timesheets and equipment time segments are distinct entities.

## Version 1.5 controlled evidence

```mermaid
erDiagram
    EQUIPMENT_STATUS_POLICY o|--o{ MAINTENANCE_EQUIPMENT : current_business_status
    EQUIPMENT_STATUS_POLICY }o--o{ EQUIPMENT_STATUS_POLICY : allowed_next
    MAINTENANCE_EQUIPMENT ||--o{ EQUIPMENT_STATUS_EVENT : immutable_history
    MAINTENANCE_EQUIPMENT ||--o{ SERVICE_AGREEMENT : covered_by
    RES_PARTNER ||--o{ SERVICE_AGREEMENT : supplier
    SERVICE_AGREEMENT o|--o{ SERVICE_AGREEMENT : renewed_from
    SERVICE_AGREEMENT o|--o{ MAINTENANCE_REQUEST : native_coverage
    MAINTENANCE_EQUIPMENT ||--o{ EQUIPMENT_TRANSFER : moves
    EQUIPMENT_TRANSFER o|--o{ EQUIPMENT_INSPECTION : immutable_origin
    EQUIPMENT_TRANSFER o|--o| EQUIPMENT_INSPECTION : accepted_receipt_evidence
```

Names above are diagram labels. Actual technical names and fields are in
DATA_DICTIONARY.json. The transfer may have several candidate inspections, but
only one selected receipt inspection; the selected inspection is unique across
transfers. Status events snapshot translated labels and source model/ID, not an
editable foreign key to arbitrary operational documents. Company/site constraints
and native maintenance identity remain authoritative.
