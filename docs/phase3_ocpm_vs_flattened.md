# Phase 3: Case-Centric Distortion vs. OCPM Findings

## 1. SAP P2P (OCEL 2.0 vs. Flattened Single-Case Views)

| View | Cases / Chains | Unique Events Kept | Process Lost (%) | Visible Activities (of 10) | `Execute Payment` Seen (Real: 1,166) | Median Cycle Time (Days) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **OCEL 2.0 (Connected Chain)** | 927 | 14,671 | **0.0%** | **10** | 1,166 (0.0%) | **21.75** |
| **Flattened by `purchase_order`** | 1,598 | 8,404 | **42.7% lost** | 4 | **1,992 (+70.8%)** | 15.17 |
| **Flattened by `goods receipt`** | 1,941 | 9,090 | **38.0% lost** | 4 | **2,437 (+109.0%)** | 7.53 |
| **Flattened by `invoice receipt`** | 927 | 5,048 | **65.6% lost** | 3 | 1,166 (0.0%) | 4.33 |
| **Flattened by `purchase_requisition`** | 927 | 2,385 | **83.7% lost** | 4 | 0 (-100%) | 4.31 |

### Key Consulting Takeaways (SAP P2P)
- **Why single-case mining fails:** Choosing `purchase_order` blinds leadership to **42.7%** of the workflow (no Requisitions, no Quotations, no Invoice Receipts, no Two-Way Match) and shrinks apparent cycle time from **21.75 days** down to **15.17 days**.
- **Convergence distortion:** Shared payments inflate by **+70.8%** under a PO view and **+109.0%** under a Goods Receipt view.

---

## 2. BPIC 2019 (Divergence Distortion: PO vs. POItem)

| View | Cases | Avg Events / Case | Avg GR Events / Case | Cases With >1 GR ("Loop Illusion") | Median Cycle Time (Days) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Flattened by `PO` (`cPOID`)** | 76,349 | 20.90 | 4.11 | **42.0%** | 71.16 |
| **Item-Level Reality (`POItem` / `cID`)** | 251,734 | 6.34 | 1.25 | **5.0%** | 64.05 |

### Key Consulting Takeaways (BPIC 2019)
- Flattening by PO merges ~3.3 line items into one tangled timeline, creating a **42.0% repeated-Goods-Receipt illusion**—whereas at the actual item level, only **5.0%** of items had multiple Goods Receipts.