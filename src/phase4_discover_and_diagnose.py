import sqlite3
import matplotlib
matplotlib.use("Agg")  # Saves PNGs cleanly without opening popup windows
import matplotlib.pyplot as plt
import pandas as pd
import pm4py

# ==========================================================
# PART A: SAP P2P — OC-PN DISCOVERY, BOTTLENECKS & RISKS
# ==========================================================
sap_path = "data/raw/procure_to_pay.sqlite"
print("1. Discovering Object-Centric Process Models on SAP P2P...")
ocel = pm4py.read_ocel2_sqlite(sap_path)

ocdfg = pm4py.discover_ocdfg(ocel)
ocpn = pm4py.discover_oc_petri_net(ocel)

print("\n--- Discovered Object-Centric Petri Net (OC-PN) Structure ---")
ocpn_rows = []
for ot, (net, im, fm) in ocpn["petri_nets"].items():
    edges_count = len(ocdfg["edges"]["event_couples"].get(ot, {}))
    ocpn_rows.append({
        "object_type": ot,
        "places": len(net.places),
        "transitions": len(net.transitions),
        "arcs": len(net.arcs),
        "ocdfg_edges": edges_count,
    })
df_ocpn = pd.DataFrame(ocpn_rows)
print(df_ocpn.to_string(index=False))

# Optional: save Graphviz OC-PN diagram if system 'dot' is installed
try:
    pm4py.save_vis_ocpn(ocpn, "dashboards/phase4_sap_ocpn.png")
    print("Saved Graphviz OC-PN image to dashboards/phase4_sap_ocpn.png")
except Exception:
    print("(Skipping Graphviz OC-PN PNG because 'dot' binary is not installed; continuing with Matplotlib charts.)")

# Reconstruct 927 payment-anchored P2P chains via O2O
ev_times = ocel.events.set_index("ocel:eid")["ocel:timestamp"]
ev_acts = ocel.events.set_index("ocel:eid")["ocel:activity"]
o2o = ocel.o2o

pay_links = {
    oid: oid
    for oid in ocel.objects.loc[ocel.objects["ocel:type"] == "payment", "ocel:oid"]
}
for _, r in o2o[o2o["ocel:oid_2"].isin(pay_links)].iterrows():
    pay_links[r["ocel:oid"]] = r["ocel:oid_2"]
for _, r in o2o[o2o["ocel:qualifier"] == "Purchase Order of Quotation"].iterrows():
    if r["ocel:oid_2"] in pay_links:
        pay_links[r["ocel:oid"]] = pay_links[r["ocel:oid_2"]]
for _, r in o2o[o2o["ocel:qualifier"] == "Quotation of PR"].iterrows():
    if r["ocel:oid_2"] in pay_links:
        pay_links[r["ocel:oid"]] = pay_links[r["ocel:oid_2"]]

rel = ocel.relations.copy()
rel["chain"] = rel["ocel:oid"].map(pay_links)
rel["ts"] = rel["ocel:eid"].map(ev_times)
rel["act"] = rel["ocel:eid"].map(ev_acts)
dedup = rel.dropna(subset=["chain"]).drop_duplicates(subset=["chain", "ocel:eid"])

piv_min = dedup.pivot_table(index="chain", columns="act", values="ts", aggfunc="min")
piv_cnt = dedup.pivot_table(index="chain", columns="act", values="ocel:eid", aggfunc="count", fill_value=0)

# Stage-to-Stage Bottlenecks
stages = [
    ("1. Create PR -> Approve PR", "Create Purchase Requisition", "Approve Purchase Requisition"),
    ("2. Approve PR -> Create RFQ", "Approve Purchase Requisition", "Create Request for Quotation"),
    ("3. Create RFQ -> Create PO", "Create Request for Quotation", "Create Purchase Order"),
    ("4. Create PO -> Approve PO", "Create Purchase Order", "Approve Purchase Order"),
    ("5. Approve PO -> Create GR", "Approve Purchase Order", "Create Goods Receipt"),
    ("6. Create GR -> Create Invoice", "Create Goods Receipt", "Create Invoice Receipt"),
    ("7. Create Invoice -> Two-Way Match", "Create Invoice Receipt", "Perform Two-Way Match"),
    ("8. Two-Way Match -> Execute Payment", "Perform Two-Way Match", "Execute Payment"),
]

stage_rows = []
for label, a, b in stages:
    diff = ((piv_min[b] - piv_min[a]).dt.total_seconds() / 86400.0).dropna()
    stage_rows.append({
        "stage": label,
        "chains_observed": len(diff),
        "median_days": round(float(diff.median()), 2),
        "mean_days": round(float(diff.mean()), 2),
        "p90_days": round(float(diff.quantile(0.9)), 2),
    })

df_stages = pd.DataFrame(stage_rows)
print("\n--- SAP P2P Stage-by-Stage Bottlenecks (Days) ---")
print(df_stages.to_string(index=False))
df_stages.to_csv("data/processed/phase4_sap_stage_bottlenecks.csv", index=False)

# Segment SAP P2P anomalies by Purchasing Group & Payment Amount
conn_sap = sqlite3.connect(sap_path)
df_pay_attr = pd.read_sql_query("""
SELECT ocel_id AS chain, CAST("Amount (DMBTR)" AS REAL) AS pay_amount,
       "Payment Method (ZLSCH)" AS payment_method
FROM object_Payment
WHERE ocel_changed_field IS NULL;
""", conn_sap)
df_po_seg = pd.read_sql_query("""
SELECT oo.ocel_target_id AS chain,
       MIN(po."Purchasing Group (EKKO-EKGRP)") AS pur_group,
       MIN(po."Vendor (EKKO-LIFNR)") AS primary_vendor
FROM object_object oo
JOIN object_Purchaseorder po
  ON oo.ocel_source_id = po.ocel_id
WHERE oo.ocel_qualifier = 'order_pm'
  AND po.ocel_changed_field IS NULL
GROUP BY oo.ocel_target_id;
""", conn_sap)
conn_sap.close()

chain_flags = pd.DataFrame({
    "chain": piv_cnt.index,
    "skipped_pr": (piv_cnt["Create Purchase Requisition"] == 0).astype(int),
    "delegated_approval": (piv_cnt["Delegate Purchase Requisition Approval"] > 0).astype(int),
    "duplicate_payment": (piv_cnt["Execute Payment"] > 1).astype(int),
    "multi_gr": (piv_cnt["Create Goods Receipt"] > 1).astype(int),
    "end_to_end_days": (
        (dedup.groupby("chain")["ts"].max() - dedup.groupby("chain")["ts"].min())
        .dt.total_seconds() / 86400.0
    ).reindex(piv_cnt.index).values,
}).reset_index(drop=True).merge(df_pay_attr, on="chain", how="left").merge(df_po_seg, on="chain", how="left")

print("\n--- SAP P2P Overall Risk Flags (927 Chains) ---")
for col, label in [
    ("skipped_pr", "Skipped Create PR (Maverick Intake)"),
    ("delegated_approval", "PR Approval Delegated (Rework)"),
    ("duplicate_payment", "Duplicate/Multiple Payments (>1 event)"),
]:
    cnt = int(chain_flags[col].sum())
    pct = chain_flags[col].mean() * 100
    spend = chain_flags.loc[chain_flags[col] == 1, "pay_amount"].sum()
    print(f"  {label:40s}: {cnt:3d} ({pct:5.1f}%) | Spend Exposure = ${spend:,.0f}")

df_pg = chain_flags.groupby("pur_group", as_index=False).agg(
    chains=("chain", "count"),
    total_spend=("pay_amount", "sum"),
    skipped_pr_pct=("skipped_pr", lambda s: round(s.mean() * 100, 1)),
    delegated_pct=("delegated_approval", lambda s: round(s.mean() * 100, 1)),
    dup_payment_pct=("duplicate_payment", lambda s: round(s.mean() * 100, 1)),
    median_e2e_days=("end_to_end_days", lambda s: round(s.median(), 2)),
).sort_values("chains", ascending=False)
print("\n--- SAP P2P Segment Breakdown by Purchasing Group ---")
print(df_pg.to_string(index=False))
df_pg.to_csv("data/processed/phase4_sap_anomalies_by_purgroup.csv", index=False)

# Chart 1: SAP P2P Bottlenecks & Risks
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
df_plot = df_stages.iloc[::-1]
axes[0].barh(df_plot["stage"], df_plot["median_days"], color="#2b6cb0", label="Median Days")
axes[0].scatter(df_plot["p90_days"], df_plot["stage"], color="#e53e3e", zorder=5, label="90th Percentile (P90)")
axes[0].set_xlabel("Duration (Days)")
axes[0].set_title("SAP P2P Stage-to-Stage Bottlenecks")
axes[0].legend(loc="lower right")
axes[0].grid(axis="x", linestyle="--", alpha=0.4)

risk_labels = ["Skipped PR\n(Maverick Intake)", "Duplicate\nPayment (>1)", "Delegated PR\nApproval (Rework)"]
risk_pcts = [
    chain_flags["skipped_pr"].mean() * 100,
    chain_flags["duplicate_payment"].mean() * 100,
    chain_flags["delegated_approval"].mean() * 100,
]
bars = axes[1].bar(risk_labels, risk_pcts, color=["#dd6b20", "#c53030", "#d69e2e"])
axes[1].set_ylabel("% of P2P Chains (n = 927)")
axes[1].set_title("SAP P2P Compliance & Payment Exceptions")
axes[1].set_ylim(0, max(risk_pcts) + 8)
for b, pct in zip(bars, risk_pcts):
    axes[1].text(b.get_x() + b.get_width() / 2, pct + 0.8, f"{pct:.1f}%", ha="center", fontweight="bold")

plt.tight_layout()
plt.savefig("dashboards/phase4_sap_bottlenecks_and_risks.png", dpi=150)
plt.close()


# ==========================================================
# PART B: BPIC 2019 — REAL-WORLD ANOMALIES & SEGMENTS
# ==========================================================
print("\n2. Diagnosing BPIC 2019 (251,734 clean POItems)...")
conn_bpic = sqlite3.connect("data/processed/bpic19.sqlite")
df_bpic = pd.read_sql_query("""
SELECT ocel_timestamp, ocel_activity, cID, cCompany, cItemCat, cVendorName, eCumNetWorth
FROM event
WHERE ocel_timestamp >= '2017-01-01'
  AND ocel_timestamp <= '2020-12-31'
  AND cID != '';
""", conn_bpic)
conn_bpic.close()

df_bpic["ts"] = pd.to_datetime(df_bpic["ocel_timestamp"], format="ISO8601")

act_min = df_bpic.pivot_table(index="cID", columns="ocel_activity", values="ts", aggfunc="min")
act_cnt = df_bpic.pivot_table(index="cID", columns="ocel_activity", values="ts", aggfunc="count", fill_value=0)
meta = df_bpic.groupby("cID", sort=False).agg(
    cCompany=("cCompany", "first"),
    cItemCat=("cItemCat", "first"),
    cVendorName=("cVendorName", "first"),
    worth=("eCumNetWorth", "max"),
    min_ts=("ts", "min"),
    max_ts=("ts", "max"),
)
meta["cycle_days"] = (meta["max_ts"] - meta["min_ts"]).dt.total_seconds() / 86400.0

meta["maverick_inv_before_po"] = (act_min["Vendor creates invoice"] < act_min["Create Purchase Order Item"])
meta["payment_block"] = (act_cnt.get("Remove Payment Block", 0) > 0)
meta["qty_change"] = (act_cnt.get("Change Quantity", 0) > 0)
meta["price_change"] = (act_cnt.get("Change Price", 0) > 0)
meta["invoice_cancelled"] = (act_cnt.get("Cancel Invoice Receipt", 0) > 0)

total_spend = float(meta["worth"].sum())
anom_rows = []
for col, name in [
    ("payment_block", "Payment Block Removed (Cash Delay)"),
    ("qty_change", "Quantity Changed (Rework)"),
    ("price_change", "Price Changed (Rework)"),
    ("invoice_cancelled", "Invoice Receipt Cancelled (Rework)"),
    ("maverick_inv_before_po", "Maverick Buying (Invoice Before PO)"),
]:
    cnt = int(meta[col].sum())
    pct_items = round(float(meta[col].mean() * 100), 2)
    spend = float(meta.loc[meta[col], "worth"].sum())
    pct_spend = round((spend / total_spend) * 100, 2)
    anom_rows.append({
        "anomaly": name,
        "po_items": cnt,
        "pct_of_items": pct_items,
        "spend_value": round(spend, 0),
        "pct_of_spend": pct_spend,
    })

df_bpic_anom = pd.DataFrame(anom_rows)
print("\n--- BPIC 2019 Compliance & Rework Summary ---")
print(df_bpic_anom.to_string(index=False))
df_bpic_anom.to_csv("data/processed/phase4_bpic19_anomalies.csv", index=False)

df_cat = meta.groupby("cItemCat", as_index=False).agg(
    po_items=("worth", "count"),
    total_spend=("worth", "sum"),
    median_cycle_days=("cycle_days", lambda s: round(s.median(), 2)),
    maverick_pct=("maverick_inv_before_po", lambda s: round(s.mean() * 100, 2)),
    pay_block_pct=("payment_block", lambda s: round(s.mean() * 100, 2)),
    price_chg_pct=("price_change", lambda s: round(s.mean() * 100, 2)),
)
print("\n--- BPIC 2019 Breakdown by Item Category (cItemCat) ---")
print(df_cat.to_string(index=False))
df_cat.to_csv("data/processed/phase4_bpic19_segment_breakdown.csv", index=False)

# Chart 2: BPIC 2019 Exception Rates & Cycle Time by Item Category
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
df_a_plot = df_bpic_anom.iloc[::-1]
axes[0].barh(df_a_plot["anomaly"], df_a_plot["pct_of_items"], color="#3182ce")
axes[0].set_xlabel("% of PO Items (n = 251,734)")
axes[0].set_title("BPIC 2019 Rework & Compliance Exceptions")
for i, v in enumerate(df_a_plot["pct_of_items"]):
    axes[0].text(v + 0.3, i, f"{v:.2f}%", va="center", fontweight="bold")
axes[0].set_xlim(0, df_a_plot["pct_of_items"].max() + 5)

axes[1].barh(df_cat["cItemCat"], df_cat["median_cycle_days"], color="#2f855a")
axes[1].set_xlabel("Median Cycle Time (Days)")
axes[1].set_title("BPIC 2019 Median Cycle Time by Item Category")
for i, v in enumerate(df_cat["median_cycle_days"]):
    axes[1].text(v + 1.0, i, f"{v:.1f}d", va="center", fontweight="bold")
axes[1].set_xlim(0, df_cat["median_cycle_days"].max() + 14)

plt.tight_layout()
plt.savefig("dashboards/phase4_bpic19_risks_and_segments.png", dpi=150)
plt.close()

print("\nPhase 4 complete! Charts saved in dashboards/ and CSVs saved in data/processed/.")