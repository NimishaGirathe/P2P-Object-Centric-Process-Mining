# Phase 2: Multi-Object P2P Schema & SQL-to-PQL Guide

## 1. Entity Relationship Map (SAP P2P — OCEL 2.0)

Unlike flat logs, **procure_to_pay.sqlite** tracks **7 interacting object types**:

```mermaid
flowchart LR
    PR["Purchase Requisition (927)"] -->|"1:1 (Quotation of PR)"| Q["Quotation (927)"]
    Q -->|"1:N (~1.72 POs per Quotation)"| PO["Purchase Order (1,598)"]
    PO -->|"1:N (~2.09 GRs per linked PO)"| GR["Goods Receipt (1,941)"]
    PO -->|"N:1 (1,598 POs -> 927 Invoices)"| IR["Invoice Receipt (927)"]
    GR -->|"N:1 (1,941 GRs -> 927 Invoices)"| IR
    IR -->|"1:1"| PAY["Payment (927)"]
    PR -.->|"M:N"| MAT["Material Line Items (1,807)"]
    PO -.->|"M:N"| MAT
```

### BPIC 2019 (Converted OCEL 1.0) Comparison
- **4 object types only:** `PO` (`76,349`), `POItem` (`251,734`, avg `3.30` items per PO), `Vendor` (`1,975`), `Resource` (`627`).
- **Missing O2O table:** Links between `PO` and `POItem` must be rebuilt from event attributes (`cPOID`, `cID`) rather than a native `object_object` table.
- **Data quality note:** Some events contain legacy/corrupt timestamps (e.g., `1948-01-26`) alongside `2018` events—flagged for cleaning in Phase 4.

---

## 2. How Celonis PQL Prevents the Fan Trap (SQL → PQL Translation)

In SQL, you prevent join duplication using **CTEs (aggregate child rows *before* joining to the parent)**.  
In **Celonis PQL**, **Pull-Up (`PU_`) functions** do that automatically!

| Business Metric | Safe SQL Pattern (CTE) | Celonis PQL Equivalent |
| :--- | :--- | :--- |
| **Goods Receipts per PO** | `LEFT JOIN (SELECT ocel_target_id, COUNT(DISTINCT ocel_source_id) ... GROUP BY ocel_target_id)` | `PU_COUNT("PO", "GOODS_RECEIPT"."GR_ID")` |
| **Avg GRs per Vendor** | Aggregate GRs to PO first, then `AVG(gr_count)` grouped by Vendor | `PU_AVG("VENDOR", PU_COUNT("PO", "GOODS_RECEIPT"."GR_ID"))` |
| **Deduplicated PO Item Value (BPIC19)** | `MAX(eCumNetWorth)` per `cID` first, then `SUM` per `cPOID` | `PU_SUM("PO", PU_FIRST("PO_ITEM", "EVENTS"."eCumNetWorth"))` |
| **PO-to-GR Lead Time (Days)** | `JULIANDAY(first_gr) - JULIANDAY(create_po)` | `CALC_THROUGHPUT(FIRST_OCCURRENCE['Create Purchase Order'] TO FIRST_OCCURRENCE['Create Goods Receipt'], REMAP_TIMESTAMPS("ACTIVITIES"."EVENTTIME", DAYS))` |
| **Avg Lead Time per Vendor** | Avg lead time grouped by Vendor after 1 row per PO | `PU_AVG("VENDOR", CALC_THROUGHPUT(FIRST_OCCURRENCE['Create Purchase Order'] TO FIRST_OCCURRENCE['Create Goods Receipt'], REMAP_TIMESTAMPS("ACTIVITIES"."EVENTTIME", DAYS)))` |