# Object-Centric Process Mining (OCPM) for SAP Procure-to-Pay: Eliminating Reporting Distortion, Bottlenecks & Compliance Leakage

An end-to-end **Celonis-style Process Intelligence** case study across **1.6M+ procurement events**. This project proves why traditional single-ID reporting distorts Procure-to-Pay (P2P) metrics, isolates hidden bottlenecks and compliance leakage across vendors and purchasing teams, and translates findings into automated **Action Flow** interventions with quantified ROI.

---

## 1. The Business Problem

In corporate purchasing, one **Purchase Requisition** can split into multiple **Purchase Orders**, arrive across partial **Goods Receipts**, and combine onto one **Invoice** and **Payment**.

Traditional process mining forces every event onto **one single ID** (usually the Purchase Order). That breaks reality in two ways:
- **Blind Spots:** Steps before or outside the PO (requests, quotes, invoices) vanish from the process map.
- **Double-Counting:** Shared invoices and payments get multiplied across every linked order or delivery, inflating spend and creating phantom rework loops.

**Object-Centric Process Mining (OCPM)** keeps all business documents connected in a multi-object network—delivering an accurate, end-to-end view of process speed, compliance, and cost.

---

## 2. Datasets Used

To demonstrate both schema mastery and real-world enterprise scale, two complementary datasets were analyzed:

| Dataset | Source & Standard | Scale | Purpose in This Study |
| :--- | :--- | :--- | :--- |
| **SAP P2P Reference Log** | `ocel-standard.org` (OCEL 2.0 SQLite) | `14,671` events · `927` chains · `$58.8M` spend · `7` object types | Full OCEL 2.0 schema with object-to-object (`o2o`) links and attribute change history. |
| **BPI Challenge 2019** | Zenodo `22663565` (Converted OCEL 1.0 → SQLite) | `1.60M` events · `251,734` items · `$1.56B` spend · `4` object types | Real-world enterprise scale; proves conversion gaps (no `o2o` links, dirty legacy dates). |

---

## 3. Project Walkthrough (End-to-End Methodology)

1. **Data Ingestion & Engineering:** Loaded the SAP P2P OCEL 2.0 database in Python (`pm4py`) and built a low-memory streaming parser to convert the 1.4 GB BPIC 2019 JSON log into an indexed SQLite warehouse (cleaning corrupt legacy `1948` timestamps).
2. **Multi-Object SQL & Celonis PQL Modeling:** Mapped `1:N` splits and `N:1` merges across P2P documents, proved how naive SQL joins create 4x spend inflation, and implemented safe Pull-Up aggregations in SQL and **Celonis PQL** (`PU_COUNT`, `PU_AVG`, `CALC_THROUGHPUT`).
3. **Flattening Distortion Experiment:** Measured exact event loss, payment inflation, and cycle-time distortion when forcing an OCEL 2.0 process onto a single Case ID.
4. **Process Discovery & Root-Cause Diagnostics:** Mined an **Object-Centric Petri Net (OC-PN)** and segmented stage bottlenecks, maverick buying, duplicate payments, and rework by Purchasing Group and Match Category.
5. **KPI Knowledge Model & ROI Simulation:** Structured metrics into 3 executive pillars, mapped root causes to **Celonis Action Flows**, and modeled conservative vs. target capacity savings.

---

## 4. Key Findings & Visual Outputs

### A. Single-Case Mining & Naive Joins Severely Distort Reality

![OCPM vs Flattened and Fan Trap](dashboards/phase6_ocpm_vs_flattened_and_fantrap.png)

- **42.7% Process Blindness:** Flattening SAP P2P by `Purchase Order` drops all Requisition, Quotation, Invoice, and Two-Way Match events—and shrinks apparent median cycle time from **21.75 days** to **15.17 days**.
- **+70.8% Fake Payment Inflation:** Shared payments (`1,166` real events) inflate to `1,992` under a PO view and `2,437` (**+109.0%**) under a Goods Receipt view.
- **4.0x SQL Fan Trap:** Joining `Payment → PO → Goods Receipt` naively turns **`$58.8M`** true spend into **`$234.7M`** (and forgetting to filter OCEL 2.0 history rows doubles spend to **`$117.6M`**).
- **Phantom Rework in BPIC 2019:** Viewing BPIC 2019 at the `PO` level suggests **42.0%** of orders have repeated deliveries—whereas item-level (`POItem`) reality is only **5.0%**.

### B. SAP P2P Bottlenecks & Team Outliers (`927` Chains · `$58.8M`)

![SAP Bottlenecks and Risks](dashboards/phase4_sap_bottlenecks_and_risks.png)

- **Biggest Delays:** `Approve PO → Goods Receipt` (**3.43d** median / **8.44d** P90) and `Two-Way Match → Payment` (**3.25d** median / **8.28d** P90).
- **Isolated Team Friction:** **100%** of PR approval delegations sit inside **Purchasing Group `001`** (`76.7%` rate vs. `0%` elsewhere).
- **Compliance & Payment Risk:** **21.4%** of chains skip Purchase Requisitions entirely, and **20.3%** trigger duplicate payment events (`$12.5M` exposure, peaking at **25.4%** in **Purchasing Group `002`**).

### C. BPIC 2019 Real-World Risks & Segments (`251,734` Items · `$1.56B`)

![BPIC 2019 Risks and Segments](dashboards/phase4_bpic19_risks_and_segments.png)

- **High-Value Maverick Buying:** Only **1.44%** of items (`3,621`) are invoiced *before* a PO is created, yet they represent **10.84% (`$169.2M`)** of total spend—driven heavily by `2-way match` (**57.95%** maverick rate).
- **Widespread Payment Blocks:** **22.18%** of items (`$397.3M`) incur payment blocks, concentrated in `3-way match, invoice before GR` (**24.26%** blocked, **66.35d** median cycle time vs. **23.70d** for `2-way match`).
- **Rework Loops:** **12.59%** of items require quantity changes (`6.99%`), price changes (`4.46%` / `$223.9M`), or invoice cancellations (`2.57%` / `$232.3M`).

---

## 5. Recommendations & Simulated Impact

![KPI and Impact Simulation](dashboards/phase5_kpi_and_impact.png)

Baseline touchless compliance stands at **50.8%** (SAP P2P) and **68.3%** (BPIC 2019). Pairing root causes with automated **Celonis Action Flows** unlocks significant AP & procurement capacity:

| Root Cause & Segment | Recommended Execution Action | Conservative (30% Cut) | Target (60% Cut) |
| :--- | :--- | :---: | :---: |
| **Payment Blocks** (`3-way match, inv before GR`) | Pre-GR warehouse reminders 48h before due date + auto-tolerance rules | `2,792 hrs` (**$125.6K**) | `5,584 hrs` (**$251.3K**) |
| **Price & Qty Rework** (`31,700` BPIC19 items) | Vendor catalog price sync & automated PO tolerance locks | `2,378 hrs` (**$107.0K**) | `4,755 hrs` (**$214.0K**) |
| **Maverick Invoices** (`2-way match`, `$169.2M`) | Hard PO-first invoice block paired with a `< $500` fast-track catalog | `453 hrs` (**$20.4K**) | `905 hrs` (**$40.7K**) |
| **Duplicate Payments** (`SAP Group 002`) | Pre-`F110` duplicate check matching Vendor + Invoice + Amount | `54 hrs` (**$2.4K**) | `108 hrs` (**$4.8K**) |
| **Approval Delegations** (`SAP Group 001`) | Rebalance release thresholds & configure backup approvers | `12 hrs` (**$0.5K**) | `24 hrs` (**$1.1K**) |
| **Total Annual Capacity Reclaimed** | *Assumes `$45/hr` AP rate and 10–45 min handling per exception* | **`5,688 hrs` (`$256.0K`)** | **`11,376 hrs` (`$511.9K`)** |

*Key Trade-off & Scope Note:* Strict no-PO invoice blocks protect `$169.2M` in spend but require a `< $500` catalog fast-track to avoid slowing urgent purchases. Because BPIC 2019 is an OCEL 1.0 conversion and SAP P2P is a benchmark simulation, live deployment would validate native SAP `EKPO`/`RSEG` links directly.

---

## 6. Semantic Annotations, MCP Server & Process CoPilot Agent (Phase 7)

To mirror how modern enterprise process intelligence exposes governed metrics to AI safely:
- **Semantic Annotation Layer (`docs/knowledge_model_annotations.json`):** Codifies KPIs, PQL logic, SLA thresholds, and fan-trap governance rules.
- **Governed MCP Server (`src/p2p_mcp_server.py`):** Exposes 7 fan-trap-safe analytical tools over `stdio` using the official `mcp` SDK (`MCPServer`).
- **Process CoPilot Agent (`src/phase7_agent_copilot.py`):** Connects as an MCP client to answer executive questions on bottlenecks, maverick risk, and ROI using governed metrics rather than raw SQL.

---
## 7. Repository Structure & Quickstart

```text
├── dashboards/   # Exported executive charts (PNG)
├── data/         # Processed summary CSVs (raw 1.4 GB logs excluded via .gitignore)
├── docs/         # Schema/PQL guide, diagnostic notes & 5-min walkthrough script
├── sql/          # SQL queries & fan-trap demonstration
└── src/          # Reproducible Python pipeline (Phases 1–7`)
```

=======


>>>>>>> 818fbde (Add Phase 7: semantic KPI annotations, P2P MCP server, and Process CoPilot agent)
---
*Tools: Python (`pm4py`, `pandas`, `matplotlib`, `ijson`), SQL (SQLite), Celonis PQL, OCEL 2.0*
