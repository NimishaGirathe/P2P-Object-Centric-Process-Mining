# Phase 5: Knowledge Model, KPI Pillars & Execution Action Plan

## 1. 3-Pillar Knowledge Model KPIs

1. **Financial & Compliance Risk**
   - *SAP P2P:* `21.4%` skipped Purchase Requisitions (`198 / 927`); `20.3%` duplicate-payment chains (`239` excess payment events, `\$12.47M` spend exposure).
   - *BPIC 2019:* `1.44%` maverick invoices before PO (`3,621` items = `\$169.17M` / `10.84%` of spend); `22.18%` payment blocks (`55,839` items = `\$397.31M`).
2. **Cycle Time & Bottlenecks**
   - *SAP P2P:* `21.75` days median E2E (`54.5%` breach `21-day` SLA). Biggest delays: `Approve PO -> Create GR` (`3.43d` median) and `Two-Way Match -> Execute Payment` (`3.25d` median).
   - *BPIC 2019:* `64.05` days median item cycle time (`53.20%` exceed `60 days`).
3. **Automation & Rework**
   - *SAP P2P:* `50.8%` clean compliant chains; `13.2%` PR delegation rework (**100% inside Purchasing Group `001`**).
   - *BPIC 2019:* `68.31%` touchless rate; `12.59%` rework (`Quantity Changed` `6.99%`, `Price Changed` `4.46%`, `Invoice Cancelled` `2.57%`).

---

## 2. Root Cause → Celonis Action Flow / Execution App Mapping

| Root Cause Found | Business Segment Driver | Recommended Execution Intervention |
| :--- | :--- | :--- |
| **Invoices created before PO** (`\$169.17M`) | `2-way match` (`57.95%` maverick rate) | **No-PO Hard Stop + Action Flow:** Auto-route unreferenced invoices to requester for retroactive PR/PO justification or reject non-exempt spend. |
| **Payment blocks delaying cash** (`\$397.31M`) | `3-way match, invoice before GR` (`24.26%` blocked) | **Pre-GR Reminder + Tolerance Rule:** Action Flow pings warehouse/requester 48h before invoice due date when GR is missing; auto-clear minor price/qty variances within policy tolerance. |
| **Duplicate payment events** (`239` excess) | Purchasing Group `002` (`25.4%` rate) | **Pre-Payment Duplicate Blocker:** Execution App flags matching Vendor + Invoice + Amount before payment run `F110` executes. |
| **PR delegation loop** (`76.7%` in one team) | Purchasing Group `001` (100% of delegations) | **Approval Matrix Rebalancing:** Update SAP release strategy thresholds and backup approver routing for Group `001`. |

---

## 3. Simulation Assumptions & Consulting Trade-offs
- **Explicit Labor Assumptions:** Loaded AP/Procurement cost of **\$45/hour**; conservative manual effort estimates (`10 min` per payment block review, `15 min` per price/qty/invoice rework, `20 min` per delegation, `25 min` per maverick review, `45 min` per duplicate payment audit).
- **Important Consulting Trade-off:** Tightening hard PO-first blocks reduces maverick risk (`\$169.17M` exposure) but can temporarily slow urgent purchases unless paired with a fast-track catalog / low-value auto-approval threshold (e.g., `< \$500`).