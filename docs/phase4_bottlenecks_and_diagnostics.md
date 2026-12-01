# Phase 4: Process Discovery, Bottlenecks & Compliance Diagnostics

## 1. SAP P2P (OCEL 2.0 — 927 Connected Chains)
- **OC-PN Model Discovered:** `pm4py.discover_oc_petri_net` mined 7 interacting Petri nets (`purchase_requisition`, `quotation`, `purchase_order`, `material`, `goods receipt`, `invoice receipt`, `payment`).
- **Top Stage Bottlenecks:**
  1. `Approve PO -> Create Goods Receipt`: **3.43 days** median (**8.44 days** P90)
  2. `Two-Way Match -> Execute Payment`: **3.25 days** median (**8.28 days** P90)
  3. `Approve PR -> Create RFQ`: **2.89 days** median (**7.81 days** P90)
- **Compliance & Financial Risk Findings:**
  - **21.4% (`198 / 927`)** skipped `Create Purchase Requisition` entirely (maverick intake).
  - **13.2% (`122 / 927`)** required `Delegate Purchase Requisition Approval` (approval rework).
  - **20.3% (`188 / 927`)** triggered **multiple `Execute Payment` events** (`1,166` total payment events for `927` payment objects = **239 excess payment events**).

## 2. BPIC 2019 (Real-World Enterprise Log — 251,734 Clean PO Items)
- **Maverick Buying (`Vendor creates invoice` before `Create Purchase Order Item`):** `3,621` items (`1.44%` of volume, **\$169.17M** spend exposure).
- **Payment Blocks (`Remove Payment Block`):** `55,839` items (**22.18%**, **\$397.31M** spend delayed).
- **Rework Loops:** Quantity changes (`6.99%`), Price changes (`4.46%`), Invoice cancellations (`2.57%`).
- **Segment Driver (`cItemCat`):** 3-way match items take **63.4–66.4 days** median vs. **23.7 days** for 2-way match and **19.9 days** for Consignment.