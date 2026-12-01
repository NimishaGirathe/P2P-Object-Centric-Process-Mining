import json
import sqlite3
from pathlib import Path
import pandas as pd
from mcp.server.mcpserver import MCPServer

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed"
SAP_DB = BASE_DIR / "data" / "raw" / "procure_to_pay.sqlite"
ANNOTATIONS_PATH = BASE_DIR / "docs" / "knowledge_model_annotations.json"

mcp = MCPServer("P2P Process Intelligence MCP")


@mcp.resource("p2p://knowledge-model/annotations")
def read_annotations_resource() -> str:
    """Expose the Semantic Knowledge Model Annotations (KPI rules & governance)."""
    return ANNOTATIONS_PATH.read_text(encoding="utf-8")


@mcp.tool()
def get_annotated_kpis() -> str:
    """List all governed KPIs, PQL logic, thresholds, and fan-trap governance rules."""
    data = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    return json.dumps(data, indent=2)


@mcp.tool()
def query_kpi_scorecard(dataset: str = "all") -> str:
    """
    Get the 3-pillar executive KPI scorecard.
    Args:
        dataset: 'SAP P2P', 'BPIC 2019', or 'all'
    """
    df = pd.read_csv(DATA_DIR / "phase5_kpi_scorecard.csv")
    if dataset.lower() != "all":
        df = df[df["dataset"].str.lower() == dataset.lower()]
    return df.to_json(orient="records", indent=2)


@mcp.tool()
def get_stage_bottlenecks() -> str:
    """Return stage-by-stage SAP P2P lead times (median, mean, P90 days) ranked slowest first."""
    df = pd.read_csv(DATA_DIR / "phase4_sap_stage_bottlenecks.csv")
    df = df.sort_values("median_days", ascending=False)
    return df.to_json(orient="records", indent=2)


@mcp.tool()
def diagnose_purchasing_group(pur_group: str = "all") -> str:
    """
    Diagnose SAP P2P anomalies (skipped PRs, delegations, duplicate payments) by Purchasing Group.
    Args:
        pur_group: e.g., '001', '002', '003', '004', '005', or 'all'
    """
    df = pd.read_csv(DATA_DIR / "phase4_sap_anomalies_by_purgroup.csv", dtype={"pur_group": str})
    if pur_group.lower() != "all":
        df = df[df["pur_group"] == pur_group.zfill(3)]
    conn = sqlite3.connect(SAP_DB)
    live_vendors = pd.read_sql_query("""
        SELECT "Purchasing Group (EKKO-EKGRP)" AS pur_group,
               COUNT(DISTINCT "Vendor (EKKO-LIFNR)") AS active_vendors
        FROM object_Purchaseorder
        WHERE ocel_changed_field IS NULL
        GROUP BY "Purchasing Group (EKKO-EKGRP)";
    """, conn)
    conn.close()
    merged = df.merge(live_vendors, on="pur_group", how="left")
    return merged.to_json(orient="records", indent=2)


@mcp.tool()
def get_bpic19_risk_segments(category: str = "all") -> str:
    """
    Get BPIC 2019 compliance risks and cycle times across item match categories (cItemCat).
    Args:
        category: Optional filter substring like '2-way' or '3-way', or 'all'
    """
    anom = pd.read_csv(DATA_DIR / "phase4_bpic19_anomalies.csv")
    seg = pd.read_csv(DATA_DIR / "phase4_bpic19_segment_breakdown.csv")
    if category.lower() != "all":
        seg = seg[seg["cItemCat"].str.lower().str.contains(category.lower(), na=False)]
    return json.dumps({
        "overall_anomalies": anom.to_dict(orient="records"),
        "segment_breakdown": seg.to_dict(orient="records"),
    }, indent=2)


@mcp.tool()
def explain_ocpm_distortion_and_fantrap() -> str:
    """Return measured proof of single-case flattening loss and 4x SQL join fan-trap inflation."""
    flat = pd.read_csv(DATA_DIR / "phase3_sap_flattening_comparison.csv")
    fan = pd.read_csv(DATA_DIR / "phase2_fan_trap_demo.csv")
    return json.dumps({
        "flattening_comparison": flat.to_dict(orient="records"),
        "fan_trap_proof": fan.to_dict(orient="records"),
    }, indent=2)


@mcp.tool()
def simulate_action_impact(scenario: str = "all") -> str:
    """
    Return simulated hours and labor savings ($45/hr) across Action Flow initiatives.
    Args:
        scenario: 'Conservative', 'Target', or 'all'
    """
    df = pd.read_csv(DATA_DIR / "phase5_impact_simulation.csv")
    if scenario.lower() != "all":
        df = df[df["scenario"].str.lower().str.contains(scenario.lower(), na=False)]
    totals = df.groupby("scenario", as_index=False)[
        ["exceptions_eliminated", "hours_saved", "labor_savings_usd"]
    ].sum()
    return json.dumps({
        "totals_by_scenario": totals.to_dict(orient="records"),
        "initiatives": df.to_dict(orient="records"),
    }, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")