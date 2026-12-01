-- ============================================================
-- Phase 2: Multi-Object P2P SQL Analysis (SAP P2P OCEL 2.0)
-- Database: data/raw/procure_to_pay.sqlite
-- ============================================================

-- 1. Object Counts & Event Touches per Object Type
SELECT
    o.ocel_type AS object_type,
    COUNT(DISTINCT o.ocel_id) AS unique_objects,
    COUNT(eo.ocel_event_id) AS total_e2o_touches,
    ROUND(1.0 * COUNT(eo.ocel_event_id) / COUNT(DISTINCT o.ocel_id), 2) AS avg_events_per_object
FROM object o
LEFT JOIN event_object eo ON o.ocel_id = eo.ocel_object_id
GROUP BY o.ocel_type
ORDER BY unique_objects DESC;

-- 2. O2O Relationship Cardinalities (Splits & Merges)
SELECT
    ocel_qualifier,
    COUNT(*) AS total_links,
    COUNT(DISTINCT ocel_source_id) AS distinct_sources,
    COUNT(DISTINCT ocel_target_id) AS distinct_targets,
    ROUND(1.0 * COUNT(*) / COUNT(DISTINCT ocel_source_id), 2) AS avg_targets_per_source,
    ROUND(1.0 * COUNT(*) / COUNT(DISTINCT ocel_target_id), 2) AS avg_sources_per_target
FROM object_object
GROUP BY ocel_qualifier
ORDER BY total_links DESC;

-- 3. PROOF: OCEL History Trap + Multi-Object Fan Trap
WITH base_pay AS (
    SELECT ocel_id, CAST("Amount (DMBTR)" AS REAL) AS amount
    FROM object_Payment
    WHERE ocel_changed_field IS NULL
)
SELECT '1. True Total Payment Spend (distinct payments)' AS method,
       COUNT(*) AS row_count, ROUND(SUM(amount), 2) AS total_amount
FROM base_pay
UNION ALL
SELECT '2. Naive Unfiltered Table (includes OCEL history rows)',
       COUNT(*), ROUND(SUM(CAST("Amount (DMBTR)" AS REAL)), 2)
FROM object_Payment
WHERE "Amount (DMBTR)" IS NOT NULL AND "Amount (DMBTR)" != ''
UNION ALL
SELECT '3. Naive Join to Purchase Orders (order_pm)',
       COUNT(*), ROUND(SUM(p.amount), 2)
FROM base_pay p
JOIN object_object oo ON oo.ocel_target_id = p.ocel_id AND oo.ocel_qualifier = 'order_pm'
UNION ALL
SELECT '4. Naive Join to PO + Goods Receipts (4x Fan Trap!)',
       COUNT(*), ROUND(SUM(p.amount), 2)
FROM base_pay p
JOIN object_object oo1 ON oo1.ocel_target_id = p.ocel_id AND oo1.ocel_qualifier = 'order_pm'
JOIN object_object oo2 ON oo2.ocel_target_id = p.ocel_id AND oo2.ocel_qualifier = 'goods_receipt_pm';

-- 4. Safe Pull-Up Aggregation by Vendor (Top 10 Vendors by PO Count)
WITH base_po AS (
    SELECT ocel_id AS po_id,
           "Vendor (EKKO-LIFNR)" AS vendor,
           "Purchasing Group (EKKO-EKGRP)" AS pur_group
    FROM object_Purchaseorder
    WHERE ocel_changed_field IS NULL
),
gr_per_po AS (
    SELECT ocel_target_id AS po_id, COUNT(DISTINCT ocel_source_id) AS gr_count
    FROM object_object
    WHERE ocel_qualifier = 'Good Receipts of Purchase Order'
    GROUP BY ocel_target_id
),
inv_per_po AS (
    SELECT ocel_source_id AS po_id, COUNT(DISTINCT ocel_target_id) AS inv_count
    FROM object_object
    WHERE ocel_qualifier = 'Invoice Receipts of Purchase Order'
    GROUP BY ocel_source_id
)
SELECT
    po.vendor,
    COUNT(DISTINCT po.po_id) AS po_count,
    ROUND(AVG(COALESCE(g.gr_count, 0)), 2) AS avg_gr_per_po,
    ROUND(AVG(COALESCE(i.inv_count, 0)), 2) AS avg_inv_per_po
FROM base_po po
LEFT JOIN gr_per_po g ON po.po_id = g.po_id
LEFT JOIN inv_per_po i ON po.po_id = i.po_id
GROUP BY po.vendor
ORDER BY po_count DESC
LIMIT 10;

-- 5. Dynamic OCEL 2.0 Attribute Changes Audit (Invoice Payment Block Changes)
SELECT
    COALESCE(ocel_changed_field, '<Initial Snapshot>') AS changed_field,
    COUNT(*) AS row_count,
    COUNT(DISTINCT ocel_id) AS distinct_invoices
FROM object_InvoiceReceipt
GROUP BY ocel_changed_field
ORDER BY row_count DESC;