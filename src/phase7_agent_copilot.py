import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER_SCRIPT = str(Path(__file__).resolve().parent / "p2p_mcp_server.py")


def route_question(question: str) -> list[tuple[str, dict]]:
    """Route a natural-language question to governed MCP tools (never raw fan-trap SQL)."""
    q = question.lower()
    calls = []
    if any(w in q for w in ["group", "team", "001", "002", "delegat", "duplicate"]):
        calls.append(("diagnose_purchasing_group", {"pur_group": "all"}))
    if any(w in q for w in ["bottleneck", "slow", "delay", "stage", "time", "lead"]):
        calls.append(("get_stage_bottlenecks", {}))
    if any(w in q for w in ["maverick", "block", "bpic", "2-way", "3-way", "rework"]):
        calls.append(("get_bpic19_risk_segments", {"category": "all"}))
    if any(w in q for w in ["flatten", "ocpm", "fan", "trap", "double", "inflate"]):
        calls.append(("explain_ocpm_distortion_and_fantrap", {}))
    if any(w in q for w in ["roi", "sav", "impact", "action", "simulat", "recommend"]):
        calls.append(("simulate_action_impact", {"scenario": "all"}))
    if any(w in q for w in ["kpi", "scorecard", "touchless", "summary", "overview"]):
        calls.append(("query_kpi_scorecard", {"dataset": "all"}))
    if not calls:
        calls.append(("query_kpi_scorecard", {"dataset": "all"}))
        calls.append(("get_annotated_kpis", {}))
    return calls


async def ask_copilot(session: ClientSession, question: str) -> None:
    print(f"\n[User Question]: {question}")
    tool_calls = route_question(question)
    for tool_name, args in tool_calls:
        print(f"  -> Calling MCP Tool: {tool_name}({args})")
        res = await session.call_tool(tool_name, arguments=args)
        payload = json.loads(res.content[0].text)

        if tool_name == "diagnose_purchasing_group":
            top_del = max(payload, key=lambda x: x["delegated_pct"])
            top_dup = max(payload, key=lambda x: x["dup_payment_pct"])
            print(
                f"  [CoPilot Insight]: Group {top_del['pur_group']} drives {top_del['delegated_pct']}% PR delegations "
                f"(vs 0% elsewhere). Group {top_dup['pur_group']} has the highest duplicate-payment rate "
                f"at {top_dup['dup_payment_pct']}% across {top_dup['active_vendors']} vendors."
            )
        elif tool_name == "get_stage_bottlenecks":
            top1, top2 = payload[0], payload[1]
            print(
                f"  [CoPilot Insight]: Top bottlenecks are '{top1['stage']}' "
                f"({top1['median_days']}d median / {top1['p90_days']}d P90) and "
                f"'{top2['stage']}' ({top2['median_days']}d median / {top2['p90_days']}d P90)."
            )
        elif tool_name == "get_bpic19_risk_segments":
            mav = next(x for x in payload["overall_anomalies"] if "Maverick" in x["anomaly"])
            blk = next(x for x in payload["overall_anomalies"] if "Payment Block" in x["anomaly"])
            print(
                f"  [CoPilot Insight]: Maverick buying touches {mav['pct_of_items']}% of items "
                f"but ${mav['spend_value']:,.0f} ({mav['pct_of_spend']}% of spend), led by 2-way match. "
                f"Payment blocks hit {blk['pct_of_items']}% of items (${blk['spend_value']:,.0f})."
            )
        elif tool_name == "explain_ocpm_distortion_and_fantrap":
            po_row = next(x for x in payload["flattening_comparison"] if "purchase_order" in x["view"])
            fan_4x = payload["fan_trap_proof"][-1]
            print(
                f"  [CoPilot Insight]: Flattening by PO drops {po_row['pct_process_lost']}% of events and "
                f"inflates payments by +{po_row['payment_inflation_pct']}%. Naive PO+GR joins inflate "
                f"spend to ${fan_4x['total_amount']:,.0f} (~4x true $58.79M)."
            )
        elif tool_name == "simulate_action_impact":
            for t in payload["totals_by_scenario"]:
                print(
                    f"  [CoPilot Insight - {t['scenario']}]: "
                    f"{t['exceptions_eliminated']:,} exceptions eliminated | "
                    f"{t['hours_saved']:,.1f} hrs | ${t['labor_savings_usd']:,.0f} saved."
                )
        elif tool_name == "query_kpi_scorecard":
            for row in payload[:4]:
                print(f"  [KPI] ({row['dataset']}) {row['kpi']}: {row['value']} [{row['count_or_exposure']}]")
        else:
            print(f"  [Annotated Rules Loaded]: {len(payload.get('annotated_kpis', []))} governed KPIs active.")


async def main() -> None:
    server_params = StdioServerParameters(command=sys.executable, args=[SERVER_SCRIPT], env=None)
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print(f"Connected to P2P MCP Server! Discovered {len(tools.tools)} governed tools:")
            for t in tools.tools:
                print(f"  * {t.name}")

            demo_questions = [
                "Which purchasing group causes approval delegations and duplicate payments, and what are the slowest stages?",
                "Where is maverick spend and payment block risk in BPIC 2019?",
                "Why can't we flatten by Purchase Order or use raw SQL joins?",
                "What is the simulated ROI of our recommended Action Flows?",
            ]
            for q in demo_questions:
                await ask_copilot(session, q)

            print("\n--- Interactive P2P CoPilot Ready (type a question, or 'exit' to quit) ---")
            while True:
                user_q = input("\nAsk P2P CoPilot > ").strip()
                if user_q.lower() in {"exit", "quit", "q", ""}:
                    break
                await ask_copilot(session, user_q)


if __name__ == "__main__":
    asyncio.run(main())