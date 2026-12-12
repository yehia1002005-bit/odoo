# Implemented process flows

```mermaid
flowchart LR
  R[Requester draft] --> S[Submit]
  S --> A[Independent supervisor approval]
  S --> X[Reject or return for amendment]
  A --> W[Create work orders]
  W --> C[Company/site/category/qualification/maintenance checks]
  C --> B[Concurrent-safe equipment/operator reservation]
  B --> D[Schedule and supervisor start]
  D --> O[Assigned operator start]
  O --> T[Productive / waiting / downtime segments]
  T --> E[Finish with output and end meter]
  E --> U[Submit operating log]
  U --> V[Independent supervisor approval]
  V --> Q[Approved quantities and hours]
  Q --> F[Commercial officer: unique native sale allocation]
  F --> I[Native invoice, posting and collection]
```

```mermaid
flowchart LR
  CI[Critical inspection failure] --> BL[Immediate service block]
  BL --> SR[Submit and independent safety review]
  SR --> MR[Native corrective maintenance]
  MR --> MC[Complete repair]
  MC --> CA[Document corrective action]
  CA --> RL[Safety release]
  RL --> AV[Dispatch allowed after all readiness checks]
```

```mermaid
flowchart LR
  FR[Fuel authorization with assigned equipment/order] --> FA[Independent approval]
  FA --> SP[One native stock transfer]
  SP --> SI[Done move: issued quantity]
  ME[Separate measurement evidence] --> MC[Measured fuel/electricity consumption]
  MC --> RA[Rate only with comparable unit and approved hours]
  RA --> AL[Review activity when above standard]
  JE[Native posted expense] --> CO[Draft expense allocation]
  CO --> CP[Lock source and verify ratio/rounded cap]
  CP --> AP[Approve allocation without another journal]
  AP --> RV[Documented reversal preserves original source]
```

Cross-company ownership transfer and canceled commercial allocation reassignment
remain outside these flows. The 1.2 paths below preserve original evidence.


```mermaid
flowchart LR
  R[Multi-category request] --> S[Snapshot approval tiers]
  S --> T[Distinct independent approvers in sequence]
  T --> Q[Request-wide peak resource cap]
  Q --> A[Reservations and approved roster checks]
  A --> E[Actual execution including overrun]
  E --> O[Independent overtime authorization when needed]
  O --> L[Approved log]
```

```mermaid
flowchart LR
  M[Old meter and raw readings] --> R[Replacement request with reason]
  R --> I[Independent approval after active logs close]
  I --> C[Closing reading retained and old meter archived]
  C --> N[New meter with initial reading and primary selection]
  N --> P[Remaining maintenance interval carried forward]
  P --> D[Threshold creates one native preventive request]
  D --> F[Native job complete advances next due value]
```

```mermaid
flowchart LR
  R[Approved rental contract] --> S[Approved segments clipped to contract period]
  S --> P[One native RFQ and vendor bill]
  J[Posted expense] --> W[Approved distribution drivers]
  W --> A[Exact rounded allocations without new journals]
  K[Posted capital and cash sources] --> C[Independent allocations]
  A --> V[Independent coverage and source signature]
  C --> V
  V --> M[Conditional ROI / break-even / historical cash payback]
  M --> X[Changed evidence invalidates certification]
```
