import sqlite3
import pandas as pd
import pm4py

# ==========================================================
# PART A: SAP P2P (OCEL 2.0 vs. Flattened Single-Case Views)
# ==========================================================
sap_path = "data/raw/procure_to_pay.sqlite"
print("Loading SAP P2P OCEL 2.0 log...")
ocel = pm4py.read_ocel2_sqlite(sap_path)

total_real_events = len(ocel.events)
total_real_activities = ocel.events["ocel:activity"].nunique()
real_payments = int((ocel.events["ocel:activity"] == "Execute Payment").sum())

# Build True End-to-End OCEL 2.0 Chains anchored by Payment via O2O links
ev_times = ocel.events.set_index("ocel:eid")["ocel:timestamp"]
rel = ocel.relations.copy()
rel["ts"] = rel["ocel:eid"].map(ev_times)

o2o = ocel.o2o
pay_links = {
    oid: oid
    for oid in ocel.objects.loc[ocel.objects["ocel:type"] == "payment", "ocel:oid"]
}
# 1-hop links into Payment (PO->Pay, GR->Pay, IR->Pay)
for _, r in o2o[o2o["ocel:oid_2"].isin(pay_links)].iterrows():
    pay_links[r["ocel:oid"]] = r["ocel:oid_2"]
# 2-hop: Quotation -> PO -> Payment
for _, r in o2o[o2o["ocel:qualifier"] == "Purchase Order of Quotation"].iterrows():
    if r["ocel:oid_2"] in pay_links:
        pay_links[r["ocel:oid"]] = pay_links[r["ocel:oid_2"]]
# 3-hop: PR -> Quotation -> PO -> Payment
for _, r in o2o[o2o["ocel:qualifier"] == "Quotation of PR"].iterrows():
    if r["ocel:oid_2"] in pay_links:
        pay_links[r["ocel:oid"]] = pay_links[r["ocel:oid_2"]]

rel["pay_chain"] = rel["ocel:oid"].map(pay_links)
dedup = rel.dropna(subset=["pay_chain"]).drop_duplicates(subset=["pay_chain", "ocel:eid"])
grp_ocel = dedup.groupby("pay_chain")["ts"].agg(["min", "max", "count"])
dur_ocel = (grp_ocel["max"] - grp_ocel["min"]).dt.total_seconds() / 86400.0

rows = [{
    "view": "OCEL 2.0 (True Multi-Object View)",
    "cases_or_chains": len(grp_ocel),
    "flattened_event_rows": total_real_events,
    "unique_events_kept": dedup["ocel:eid"].nunique(),
    "pct_process_lost": 0.0,
    "activities_visible": total_real_activities,
    "payment_events_seen": real_payments,
    "payment_inflation_pct": 0.0,
    "median_cycle_days": round(float(dur_ocel.median()), 2),
    "mean_cycle_days": round(float(dur_ocel.mean()), 2),
    "p90_cycle_days": round(float(dur_ocel.quantile(0.9)), 2),
}]

# Compare against flattened single-case views
for obj_type in [
    "purchase_order",
    "goods receipt",
    "invoice receipt",
    "purchase_requisition",
    "payment",
    "material",
]:
    flat = pm4py.ocel_flattening(ocel, obj_type)
    grp = flat.groupby("case:concept:name")["time:timestamp"].agg(["min", "max"])
    dur = (grp["max"] - grp["min"]).dt.total_seconds() / 86400.0
    unique_kept = flat["ocel:eid"].nunique()
    pay_seen = int((flat["concept:name"] == "Execute Payment").sum())

    rows.append({
        "view": f"Flattened by {obj_type}",
        "cases_or_chains": len(grp),
        "flattened_event_rows": len(flat),
        "unique_events_kept": unique_kept,
        "pct_process_lost": round((1 - unique_kept / total_real_events) * 100, 1),
        "activities_visible": flat["concept:name"].nunique(),
        "payment_events_seen": pay_seen,
        "payment_inflation_pct": round(((pay_seen - real_payments) / real_payments) * 100, 1),
        "median_cycle_days": round(float(dur.median()), 2),
        "mean_cycle_days": round(float(dur.mean()), 2),
        "p90_cycle_days": round(float(dur.quantile(0.9)), 2),
    })

df_sap_comp = pd.DataFrame(rows)
print("\n=== [1] SAP P2P: OCEL 2.0 vs. Flattened Single-Case Views ===")
print(df_sap_comp.to_string(index=False))
df_sap_comp.to_csv("data/processed/phase3_sap_flattening_comparison.csv", index=False)


# ==========================================================
# PART B: BPIC 2019 (PO Level vs. POItem Level Divergence)
# ==========================================================
print("\nLoading BPIC 2019 clean events (excluding corrupt 1948 typos)...")
conn = sqlite3.connect("data/processed/bpic19.sqlite")
df_bpic = pd.read_sql_query("""
SELECT ocel_timestamp, ocel_activity, cPOID, cID
FROM event
WHERE ocel_timestamp >= '2017-01-01'
  AND ocel_timestamp <= '2020-12-31'
  AND cPOID != ''
  AND cID != '';
""", conn)
conn.close()

df_bpic["ts"] = pd.to_datetime(df_bpic["ocel_timestamp"], format="ISO8601")
df_bpic["is_gr"] = (df_bpic["ocel_activity"] == "Record Goods Receipt").astype(int)

bpic_rows = []
for col, label in [("cPOID", "Flattened by PO (cPOID)"), ("cID", "Item-Level Reality (cID / POItem)")]:
    g = df_bpic.groupby(col, sort=False).agg(
        min_ts=("ts", "min"),
        max_ts=("ts", "max"),
        events=("ts", "count"),
        gr_events=("is_gr", "sum"),
    )
    dur = (g["max_ts"] - g["min_ts"]).dt.total_seconds() / 86400.0
    bpic_rows.append({
        "view": label,
        "cases": len(g),
        "avg_events_per_case": round(float(g["events"].mean()), 2),
        "avg_gr_per_case": round(float(g["gr_events"].mean()), 2),
        "pct_cases_with_multi_gr": round(float((g["gr_events"] > 1).mean() * 100), 1),
        "median_cycle_days": round(float(dur.median()), 2),
        "mean_cycle_days": round(float(dur.mean()), 2),
    })

df_bpic_comp = pd.DataFrame(bpic_rows)
print("\n=== [2] BPIC 2019: PO Flattening vs. POItem Reality ===")
print(df_bpic_comp.to_string(index=False))
df_bpic_comp.to_csv("data/processed/phase3_bpic19_flattening_comparison.csv", index=False)

print("\nPhase 3 complete! Saved comparison CSVs to data/processed/.")