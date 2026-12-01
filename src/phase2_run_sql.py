import sqlite3
import pandas as pd

sap_db = "data/raw/procure_to_pay.sqlite"
bpic_db = "data/processed/bpic19.sqlite"

# ==========================================================
# PART A: SAP P2P (OCEL 2.0) SQL ANALYSIS
# ==========================================================
conn_sap = sqlite3.connect(sap_db)

print("=== [1] SAP P2P: Objects & Event Touches ===")
df_obj = pd.read_sql_query("""
SELECT o.ocel_type AS object_type,
       COUNT(DISTINCT o.ocel_id) AS unique_objects,
       COUNT(eo.ocel_event_id) AS total_e2o_touches,
       ROUND(1.0 * COUNT(eo.ocel_event_id) / COUNT(DISTINCT o.ocel_id), 2) AS avg_events_per_object
FROM object o
LEFT JOIN event_object eo ON o.ocel_id = eo.ocel_object_id
GROUP BY o.ocel_type
ORDER BY unique_objects DESC;
""", conn_sap)
print(df_obj.to_string(index=False))

print("\n=== [2] SAP P2P: O2O Relationship Cardinalities ===")
df_card = pd.read_sql_query("""
SELECT ocel_qualifier,
       COUNT(*) AS total_links,
       COUNT(DISTINCT ocel_source_id) AS distinct_sources,
       COUNT(DISTINCT ocel_target_id) AS distinct_targets,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT ocel_source_id), 2) AS avg_targets_per_source,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT ocel_target_id), 2) AS avg_sources_per_target
FROM object_object
GROUP BY ocel_qualifier
ORDER BY total_links DESC;
""", conn_sap)
print(df_card.to_string(index=False))
df_card.to_csv("data/processed/phase2_sap_cardinalities.csv", index=False)

print("\n=== [3] SAP P2P: Fan-Trap & OCEL Snapshot Trap Proof ===")
df_fan = pd.read_sql_query("""
WITH base_pay AS (
    SELECT ocel_id, CAST("Amount (DMBTR)" AS REAL) AS amount
    FROM object_Payment
    WHERE ocel_changed_field IS NULL
)
SELECT '1. True Total Payment Spend' AS method,
       COUNT(*) AS row_count, ROUND(SUM(amount), 2) AS total_amount
FROM base_pay
UNION ALL
SELECT '2. Naive Unfiltered Payment Table (2x History Trap)',
       COUNT(*), ROUND(SUM(CAST("Amount (DMBTR)" AS REAL)), 2)
FROM object_Payment
WHERE "Amount (DMBTR)" IS NOT NULL AND "Amount (DMBTR)" != ''
UNION ALL
SELECT '3. Naive Join to Purchase Orders (1.6x Fan Trap)',
       COUNT(*), ROUND(SUM(p.amount), 2)
FROM base_pay p
JOIN object_object oo ON oo.ocel_target_id = p.ocel_id AND oo.ocel_qualifier = 'order_pm'
UNION ALL
SELECT '4. Naive Join to PO + GR (4.0x Fan Trap!)',
       COUNT(*), ROUND(SUM(p.amount), 2)
FROM base_pay p
JOIN object_object oo1 ON oo1.ocel_target_id = p.ocel_id AND oo1.ocel_qualifier = 'order_pm'
JOIN object_object oo2 ON oo2.ocel_target_id = p.ocel_id AND oo2.ocel_qualifier = 'goods_receipt_pm';
""", conn_sap)
print(df_fan.to_string(index=False))
df_fan.to_csv("data/processed/phase2_fan_trap_demo.csv", index=False)

conn_sap.close()

# ==========================================================
# PART B: BPIC 2019 (OCEL 1.0) PULL-UP AGGREGATION
# ==========================================================
conn_bpic = sqlite3.connect(bpic_db)
print("\n=== [4] Adding fast lookup indexes to bpic19.sqlite (one-time, ~5-10s)... ===")
conn_bpic.execute("CREATE INDEX IF NOT EXISTS idx_event_cpoid ON event(cPOID);")
conn_bpic.execute("CREATE INDEX IF NOT EXISTS idx_event_cid ON event(cID);")
conn_bpic.commit()

print("\n=== [5] BPIC 2019: Event-Sum Trap vs Safe Pull-Up Spend (Top 10 Vendors) ===")
df_bpic_vendor = pd.read_sql_query("""
WITH item_level AS (
    -- Pull up event rows -> 1 row per POItem (cID) first!
    SELECT
        cID,
        cPOID,
        cVendorName,
        COUNT(*) AS events_for_item,
        MAX(COALESCE(eCumNetWorth, 0)) AS item_net_worth,
        SUM(COALESCE(eCumNetWorth, 0)) AS naive_inflated_worth
    FROM event
    WHERE cID != ''
    GROUP BY cID, cPOID, cVendorName
)
SELECT
    cVendorName AS vendor,
    COUNT(DISTINCT cPOID) AS total_pos,
    COUNT(DISTINCT cID) AS total_po_items,
    ROUND(1.0 * COUNT(DISTINCT cID) / COUNT(DISTINCT cPOID), 2) AS avg_items_per_po,
    ROUND(SUM(item_net_worth), 2) AS true_pullup_worth,
    ROUND(SUM(naive_inflated_worth), 2) AS naive_event_sum_worth,
    ROUND(SUM(naive_inflated_worth) / NULLIF(SUM(item_net_worth), 0), 2) AS inflation_factor
FROM item_level
GROUP BY cVendorName
ORDER BY total_po_items DESC
LIMIT 10;
""", conn_bpic)
print(df_bpic_vendor.to_string(index=False))
df_bpic_vendor.to_csv("data/processed/phase2_bpic19_vendor_pullup.csv", index=False)

conn_bpic.close()
print("\nPhase 2 complete! Saved CSVs inside data/processed/.")