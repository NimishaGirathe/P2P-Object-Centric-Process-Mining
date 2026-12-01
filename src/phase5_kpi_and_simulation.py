import sqlite3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import pm4py

# ==========================================================
# 1. COMPUTE EXACT 3-PILLAR KPIs (SAP P2P + BPIC 2019)
# ==========================================================
print("Computing Phase 5 KPI Scorecard across both datasets...")

# --- SAP P2P ---
ocel = pm4py.read_ocel2_sqlite("data/raw/procure_to_pay.sqlite")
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
piv_cnt = dedup.pivot_table(index="chain", columns="act", values="ocel:eid", aggfunc="count", fill_value=0)

conn_sap = sqlite3.connect("data/raw/procure_to_pay.sqlite")
pay_df = pd.read_sql_query("""
SELECT ocel_id AS chain, CAST("Amount (DMBTR)" AS REAL) AS pay_amount
FROM object_Payment WHERE ocel_changed_field IS NULL;
""", conn_sap)
conn_sap.close()

sap_dur = ((dedup.groupby("chain")["ts"].max() - dedup.groupby("chain")["ts"].min()).dt.total_seconds() / 86400.0).reindex(piv_cnt.index)
sap_kpi = pd.DataFrame({
    "chain": piv_cnt.index.to_numpy(),
    "skipped_pr": (piv_cnt["Create Purchase Requisition"] == 0).to_numpy(),
    "delegated": (piv_cnt["Delegate Purchase Requisition Approval"] > 0).to_numpy(),
    "dup_pay": (piv_cnt["Execute Payment"] > 1).to_numpy(),
    "excess_pay_events": (piv_cnt["Execute Payment"] - 1).clip(lower=0).to_numpy(),
    "e2e_days": sap_dur.to_numpy(),
}).merge(pay_df, on="chain", how="left")

sap_kpi["touchless_compliant"] = ~(sap_kpi["skipped_pr"] | sap_kpi["delegated"] | sap_kpi["dup_pay"])

# --- BPIC 2019 ---
conn_bpic = sqlite3.connect("data/processed/bpic19.sqlite")
df_b = pd.read_sql_query("""
SELECT ocel_timestamp, ocel_activity, cID, eCumNetWorth
FROM event
WHERE ocel_timestamp >= '2017-01-01'
  AND ocel_timestamp <= '2020-12-31'
  AND cID != '';
""", conn_bpic)
conn_bpic.close()

df_b["ts"] = pd.to_datetime(df_b["ocel_timestamp"], format="ISO8601")
act_min = df_b.pivot_table(index="cID", columns="ocel_activity", values="ts", aggfunc="min")
act_cnt = df_b.pivot_table(index="cID", columns="ocel_activity", values="ts", aggfunc="count", fill_value=0)
b_meta = df_b.groupby("cID", sort=False).agg(
    worth=("eCumNetWorth", "max"),
    min_ts=("ts", "min"),
    max_ts=("ts", "max"),
)
b_meta["days"] = (b_meta["max_ts"] - b_meta["min_ts"]).dt.total_seconds() / 86400.0
b_meta["maverick"] = (act_min["Vendor creates invoice"] < act_min["Create Purchase Order Item"]).fillna(False)
b_meta["pay_block"] = act_cnt.get("Remove Payment Block", 0) > 0
b_meta["qty_chg"] = act_cnt.get("Change Quantity", 0) > 0
b_meta["price_chg"] = act_cnt.get("Change Price", 0) > 0
b_meta["inv_cancel"] = act_cnt.get("Cancel Invoice Receipt", 0) > 0
b_meta["rework_any"] = b_meta["qty_chg"] | b_meta["price_chg"] | b_meta["inv_cancel"]
b_meta["touchless"] = ~(b_meta["maverick"] | b_meta["pay_block"] | b_meta["rework_any"])

# Build unified 3-Pillar Scorecard
sap_touchless_pct = round(float(sap_kpi["touchless_compliant"].mean() * 100), 1)
bpic_touchless_pct = round(float(b_meta["touchless"].mean() * 100), 2)

scorecard = [
    {"pillar": "1. Financial & Compliance Risk", "dataset": "SAP P2P", "kpi": "Maverick Intake Rate (Skipped PR)", "value": f"{sap_kpi['skipped_pr'].mean()*100:.1f}%", "count_or_exposure": f"{int(sap_kpi['skipped_pr'].sum())} / 927 chains"},
    {"pillar": "1. Financial & Compliance Risk", "dataset": "SAP P2P", "kpi": "Duplicate Payment Exposure", "value": f"{sap_kpi['dup_pay'].mean()*100:.1f}%", "count_or_exposure": f"{int(sap_kpi['excess_pay_events'].sum())} excess events (${sap_kpi.loc[sap_kpi['dup_pay'], 'pay_amount'].sum():,.0f})"},
    {"pillar": "1. Financial & Compliance Risk", "dataset": "BPIC 2019", "kpi": "Maverick Buying (Invoice Before PO)", "value": f"{b_meta['maverick'].mean()*100:.2f}%", "count_or_exposure": f"{int(b_meta['maverick'].sum()):,} items (${b_meta.loc[b_meta['maverick'], 'worth'].sum():,.0f} spend)"},
    {"pillar": "1. Financial & Compliance Risk", "dataset": "BPIC 2019", "kpi": "Payment Block Rate", "value": f"{b_meta['pay_block'].mean()*100:.2f}%", "count_or_exposure": f"{int(b_meta['pay_block'].sum()):,} items (${b_meta.loc[b_meta['pay_block'], 'worth'].sum():,.0f} spend)"},
    {"pillar": "2. Cycle Time & Bottlenecks", "dataset": "SAP P2P", "kpi": "End-to-End Median Cycle Time", "value": f"{sap_kpi['e2e_days'].median():.2f} days", "count_or_exposure": f"P90 = {sap_kpi['e2e_days'].quantile(0.9):.2f} days"},
    {"pillar": "2. Cycle Time & Bottlenecks", "dataset": "SAP P2P", "kpi": "SLA Breach Share (> 21 days)", "value": f"{(sap_kpi['e2e_days'] > 21).mean()*100:.1f}%", "count_or_exposure": f"{int((sap_kpi['e2e_days'] > 21).sum())} / 927 chains"},
    {"pillar": "2. Cycle Time & Bottlenecks", "dataset": "BPIC 2019", "kpi": "Item Median Cycle Time", "value": f"{b_meta['days'].median():.2f} days", "count_or_exposure": f"SLA > 60d breach = {(b_meta['days'] > 60).mean()*100:.2f}%"},
    {"pillar": "3. Automation & Rework", "dataset": "SAP P2P", "kpi": "Touchless / Compliant Rate", "value": f"{sap_touchless_pct:.1f}%", "count_or_exposure": f"{int(sap_kpi['touchless_compliant'].sum())} / 927 chains"},
    {"pillar": "3. Automation & Rework", "dataset": "SAP P2P", "kpi": "PR Delegation Rework Rate", "value": f"{sap_kpi['delegated'].mean()*100:.1f}%", "count_or_exposure": f"{int(sap_kpi['delegated'].sum())} chains (100% in Pur. Group 001)"},
    {"pillar": "3. Automation & Rework", "dataset": "BPIC 2019", "kpi": "Touchless Item Rate", "value": f"{bpic_touchless_pct:.2f}%", "count_or_exposure": f"{int(b_meta['touchless'].sum()):,} / {len(b_meta):,} items"},
    {"pillar": "3. Automation & Rework", "dataset": "BPIC 2019", "kpi": "Rework Rate (Qty / Price / Cancel)", "value": f"{b_meta['rework_any'].mean()*100:.2f}%", "count_or_exposure": f"{int(b_meta['rework_any'].sum()):,} items"},
]

df_scorecard = pd.DataFrame(scorecard)
print("\n=== [1] 3-PILLAR KNOWLEDGE MODEL KPI SCORECARD ===")
print(df_scorecard.to_string(index=False))
df_scorecard.to_csv("data/processed/phase5_kpi_scorecard.csv", index=False)


# ==========================================================
# 2. SIMULATED OPERATIONAL IMPACT (TRANSPARENT ASSUMPTIONS)
# ==========================================================
# Explicit Assumptions (Documented clearly for consulting defense):
# - Analyst/AP hourly loaded rate = $45/hour
# - Manual rework handling time:
#     * BPIC19 Qty/Price change or Invoice cancellation = 15 min (0.25 hrs)
#     * BPIC19 Payment Block manual investigation/release = 10 min (0.167 hrs)
#     * SAP P2P PR Delegation handling = 20 min (0.333 hrs)
#     * SAP P2P Duplicate Payment investigation/recovery = 45 min (0.75 hrs)
# - Intervention adoption scenarios:
#     * Conservative = 30% reduction in targeted exceptions
#     * Target       = 60% reduction in targeted exceptions

HOURLY_RATE = 45.0

n_rework_bpic = int(b_meta["rework_any"].sum())        # 31,700 items
n_blocks_bpic = int(b_meta["pay_block"].sum())         # 55,839 items
n_maverick_bpic = int(b_meta["maverick"].sum())        # 3,621 items
n_deleg_sap = int(sap_kpi["delegated"].sum())          # 122 chains
n_dup_sap = int(sap_kpi["excess_pay_events"].sum())    # 239 excess payment events

initiatives = [
    {
        "initiative": "1. Auto-Tolerance & Pre-GR Reminders (BPIC19 Payment Blocks)",
        "dataset": "BPIC 2019",
        "baseline_events": n_blocks_bpic,
        "hours_per_case": 10 / 60.0,
    },
    {
        "initiative": "2. Catalog Price/Qty Validation (BPIC19 Rework Loops)",
        "dataset": "BPIC 2019",
        "baseline_events": n_rework_bpic,
        "hours_per_case": 15 / 60.0,
    },
    {
        "initiative": "3. Hard PO-First Control (BPIC19 Maverick Invoices)",
        "dataset": "BPIC 2019",
        "baseline_events": n_maverick_bpic,
        "hours_per_case": 25 / 60.0,
    },
    {
        "initiative": "4. Pre-Payment Duplicate Check (SAP P2P Group 002 Focus)",
        "dataset": "SAP P2P",
        "baseline_events": n_dup_sap,
        "hours_per_case": 45 / 60.0,
    },
    {
        "initiative": "5. Fix Delegation Matrix (SAP P2P Group 001)",
        "dataset": "SAP P2P",
        "baseline_events": n_deleg_sap,
        "hours_per_case": 20 / 60.0,
    },
]

sim_rows = []
for item in initiatives:
    base_hrs = item["baseline_events"] * item["hours_per_case"]
    for scenario, rate in [("Conservative (30%)", 0.30), ("Target (60%)", 0.60)]:
        hrs_saved = base_hrs * rate
        usd_saved = hrs_saved * HOURLY_RATE
        sim_rows.append({
            "initiative": item["initiative"],
            "dataset": item["dataset"],
            "scenario": scenario,
            "baseline_exceptions": item["baseline_events"],
            "exceptions_eliminated": round(item["baseline_events"] * rate),
            "hours_saved": round(hrs_saved, 1),
            "labor_savings_usd": round(usd_saved, 0),
        })

df_sim = pd.DataFrame(sim_rows)
print("\n=== [2] IMPACT SIMULATION SUMMARY BY SCENARIO ===")
print(df_sim.groupby("scenario")[["exceptions_eliminated", "hours_saved", "labor_savings_usd"]].sum())
df_sim.to_csv("data/processed/phase5_impact_simulation.csv", index=False)

# Chart: Touchless vs Non-Touchless + Simulated Labor Savings
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))

datasets = ["SAP P2P\n(n = 927 chains)", "BPIC 2019\n(n = 251,734 items)"]
touch_vals = [sap_touchless_pct, bpic_touchless_pct]
excep_vals = [100 - sap_touchless_pct, 100 - bpic_touchless_pct]

axes[0].bar(datasets, touch_vals, color="#2f855a", label="Touchless / Compliant (%)")
axes[0].bar(datasets, excep_vals, bottom=touch_vals, color="#e53e3e", alpha=0.85, label="Has Exception / Rework (%)")
axes[0].set_ylabel("Share of Process (%)")
axes[0].set_title("Touchless Rate vs. Exception Rate")
axes[0].set_ylim(0, 112)
axes[0].legend(loc="upper right")
for i, (t, e) in enumerate(zip(touch_vals, excep_vals)):
    axes[0].text(i, t / 2, f"{t:.1f}%\nClean", ha="center", va="center", color="white", fontweight="bold")
    axes[0].text(i, t + e / 2, f"{e:.1f}%\nExceptions", ha="center", va="center", color="white", fontweight="bold")

df_target = df_sim[df_sim["scenario"] == "Target (60%)"].iloc[::-1]
df_cons = df_sim[df_sim["scenario"] == "Conservative (30%)"].iloc[::-1]
y_pos = range(len(df_target))
axes[1].barh(y_pos, df_target["labor_savings_usd"] / 1000.0, color="#90cdf4", label="Target (60% Reduction)")
axes[1].barh(y_pos, df_cons["labor_savings_usd"] / 1000.0, color="#2b6cb0", label="Conservative (30% Reduction)")
axes[1].set_yticks(list(y_pos))
axes[1].set_yticklabels([x.split("(")[0].strip() for x in df_target["initiative"]])
axes[1].set_xlabel("Simulated Labor Savings ($ Thousands @ $45/hr)")
axes[1].set_title("Simulated Operational Savings by Initiative")
axes[1].legend(loc="lower right")
for i, v in enumerate(df_target["labor_savings_usd"] / 1000.0):
    axes[1].text(v + 3, i, f"${v:,.1f}K", va="center", fontsize=9, fontweight="bold")
axes[1].set_xlim(0, (df_target["labor_savings_usd"].max() / 1000.0) * 1.2)

plt.tight_layout()
plt.savefig("dashboards/phase5_kpi_and_impact.png", dpi=150)
plt.close()

print("\nPhase 5 complete! Saved CSVs in data/processed/ and chart in dashboards/phase5_kpi_and_impact.png.")