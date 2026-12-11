# Implemented entity relationships

Native entities are marked NATIVE; helper abstract models and transient dashboard
state are omitted. Detailed fields and selections are exported from the actual registry
in DATA_DICTIONARY.json. Optional bridges add their edges only when installed.

```mermaid
erDiagram
  COMPANY_NATIVE ||--o{ LOCATION : scopes
  CATEGORY_NATIVE ||--o{ EQUIPMENT_NATIVE : classifies
  LOCATION ||--o{ EQUIPMENT_NATIVE : operational_site
  EQUIPMENT_NATIVE ||--o{ METER : has
  METER ||--o{ READING : records
  EQUIPMENT_NATIVE ||--o{ TRANSFER : hands_over
  EQUIPMENT_NATIVE ||--o{ CAPACITY : plans_daily
  REQUEST ||--o{ WORK_ORDER : authorizes
  WORK_ORDER ||--o{ ASSIGNMENT : dispatches
  EQUIPMENT_NATIVE ||--o{ ASSIGNMENT : reserves
  USER_NATIVE ||--o{ ASSIGNMENT : operates
  USER_NATIVE ||--o{ QUALIFICATION : holds
  CATEGORY_NATIVE ||--o{ QUALIFICATION : qualifies
  ASSIGNMENT ||--o{ OPERATION_LOG : executes
  OPERATION_LOG ||--o{ TIME_SEGMENT : partitions
  OPERATION_LOG ||--o{ READING : proves_metering
  EQUIPMENT_NATIVE ||--o{ INSPECTION : inspected
  INSPECTION_TEMPLATE ||--o{ TEMPLATE_ITEM : defines
  INSPECTION_TEMPLATE ||--o{ INSPECTION : snapshots
  INSPECTION ||--o{ INSPECTION_RESULT : preserves
  INSPECTION }o--o| MAINTENANCE_REQUEST_NATIVE : corrects
  EQUIPMENT_NATIVE ||--o{ MAINTENANCE_REQUEST_NATIVE : maintains
  WORK_ORDER ||--o{ FUEL_AUTHORIZATION : authorizes
  FUEL_AUTHORIZATION }o--o| STOCK_PICKING_NATIVE : issues
  FUEL_AUTHORIZATION ||--o{ STOCK_MOVE_NATIVE : validates
  OPERATION_LOG ||--o{ MEASURED_ENERGY : measures
  PRODUCT_NATIVE ||--o{ MEASURED_ENERGY : supplies_unit
  EQUIPMENT_NATIVE ||--o{ COST_ALLOCATION : costs
  WORK_ORDER o|--o{ COST_ALLOCATION : analyzes
  JOURNAL_LINE_NATIVE o|--o{ COST_ALLOCATION : posted_source
  WORK_ORDER ||--o| SALE_ORDER_NATIVE : quotes
  OPERATION_LOG ||--o| SALE_LINE_NATIVE : uniquely_allocates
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
