import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

df_flat = pd.read_csv("data/processed/phase3_sap_flattening_comparison.csv")
df_fan = pd.read_csv("data/processed/phase2_fan_trap_demo.csv")

fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))

# Left: % of Process Lost When Flattening by Single Case ID
df_f = df_flat.iloc[1:].iloc[::-1]  # exclude OCEL 2.0 (0% lost)
axes[0].barh(df_f["view"], df_f["pct_process_lost"], color="#c53030", alpha=0.85)
axes[0].set_xlabel("% of True Process Events Lost (Blind Spots)")
axes[0].set_title("Case-Centric Deficiency: Events Lost vs. OCEL 2.0")
axes[0].set_xlim(0, 108)
for i, v in enumerate(df_f["pct_process_lost"]):
    axes[0].text(v + 1.5, i, f"{v:.1f}%", va="center", fontweight="bold")

# Right: Spend Inflation from OCEL History + Multi-Object Fan Trap
df_fn = df_fan.iloc[::-1]
colors = ["#c53030", "#dd6b20", "#d69e2e", "#2f855a"]
axes[1].barh(df_fn["method"], df_fn["total_amount"] / 1e6, color=colors)
axes[1].set_xlabel("Reported Payment Spend ($ Millions)")
axes[1].set_title("Join Fan-Trap & Snapshot Duplication Proof (True = $58.8M)")
axes[1].set_xlim(0, (df_fn["total_amount"].max() / 1e6) * 1.18)
for i, v in enumerate(df_fn["total_amount"] / 1e6):
    axes[1].text(v + 3, i, f"${v:,.1f}M", va="center", fontweight="bold")

plt.tight_layout()
plt.savefig("dashboards/phase6_ocpm_vs_flattened_and_fantrap.png", dpi=150)
plt.close()
print("Saved dashboards/phase6_ocpm_vs_flattened_and_fantrap.png")