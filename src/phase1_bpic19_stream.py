import json
import sqlite3
import ijson

bpic_json = "data/raw/BPIC19.jsonocel"
bpic_db = "data/processed/bpic19.sqlite"

conn = sqlite3.connect(bpic_db)
cur = conn.cursor()
cur.execute("PRAGMA journal_mode=WAL;")
cur.execute("PRAGMA synchronous=OFF;")

cur.executescript("""
DROP TABLE IF EXISTS event;
DROP TABLE IF EXISTS object;
DROP TABLE IF EXISTS event_object;

CREATE TABLE event (
    ocel_id TEXT PRIMARY KEY,
    ocel_timestamp TEXT,
    ocel_activity TEXT,
    cPOID TEXT,
    cID TEXT,
    cVendor TEXT,
    cVendorName TEXT,
    cCompany TEXT,
    cDocType TEXT,
    cItemCat TEXT,
    eCumNetWorth REAL,
    resource TEXT,
    vmap_json TEXT
);

CREATE TABLE object (
    ocel_id TEXT PRIMARY KEY,
    ocel_type TEXT
);

CREATE TABLE event_object (
    ocel_event_id TEXT,
    ocel_object_id TEXT
);
""")

# 1. Read metadata (first few lines)
with open(bpic_json, "rb") as f:
    for key, val in ijson.kvitems(f, "ocel:global-log"):
        if key in ("ocel:version", "ocel:object-types"):
            print(f"Metadata {key}: {val}")

# 2. Stream EVENTS one by one (low RAM)
print("\nStreaming EVENTS into SQLite (progress updates every 200,000)...")
ev_batch = []
rel_batch = []
ev_count = 0
rel_count = 0

with open(bpic_json, "rb") as f:
    for ev_id, ev in ijson.kvitems(f, "ocel:events"):
        vmap = ev.get("ocel:vmap", {})
        worth = vmap.get("eCumNetWorth")
        ev_batch.append((
            ev_id,
            ev.get("ocel:timestamp"),
            ev.get("ocel:activity"),
            str(vmap.get("cPOID", "")),
            str(vmap.get("cID", "")),
            str(vmap.get("cVendor", "")),
            str(vmap.get("cVendorName", "")),
            str(vmap.get("cCompany", "")),
            str(vmap.get("cDocType", "")),
            str(vmap.get("cItemCat", "")),
            float(worth) if worth is not None else None,
            str(vmap.get("resource", "")),
            json.dumps(vmap, default=str),
        ))
        for oid in ev.get("ocel:omap", []):
            rel_batch.append((ev_id, oid))

        ev_count += 1
        if len(ev_batch) >= 10000:
            cur.executemany("INSERT INTO event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", ev_batch)
            cur.executemany("INSERT INTO event_object VALUES (?,?)", rel_batch)
            rel_count += len(rel_batch)
            ev_batch.clear()
            rel_batch.clear()
            if ev_count % 200000 == 0:
                print(f"  ... {ev_count:,} events processed")

if ev_batch:
    cur.executemany("INSERT INTO event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", ev_batch)
    cur.executemany("INSERT INTO event_object VALUES (?,?)", rel_batch)
    rel_count += len(rel_batch)

conn.commit()
print(f"Finished events: {ev_count:,} | E2O links: {rel_count:,}")

# 3. Stream OBJECTS one by one
print("\nStreaming OBJECTS into SQLite...")
obj_batch = []
obj_count = 0

with open(bpic_json, "rb") as f:
    for oid, obj in ijson.kvitems(f, "ocel:objects"):
        obj_batch.append((oid, obj.get("ocel:type")))
        obj_count += 1
        if len(obj_batch) >= 10000:
            cur.executemany("INSERT INTO object VALUES (?,?)", obj_batch)
            obj_batch.clear()

if obj_batch:
    cur.executemany("INSERT INTO object VALUES (?,?)", obj_batch)

conn.commit()
print(f"Finished objects: {obj_count:,}")

# 4. Print Phase 1 inspection summary
print("\n--- BPIC19 PHASE 1 SUMMARY ---")
print("Object counts by type:")
for row in cur.execute("SELECT ocel_type, COUNT(*) FROM object GROUP BY ocel_type ORDER BY COUNT(*) DESC;"):
    print(f"  {row[0]}: {row[1]:,}")

print("\nSample 5 events:")
for row in cur.execute("SELECT ocel_id, ocel_timestamp, ocel_activity, cPOID, cVendorName FROM event LIMIT 5;"):
    print(" ", row)

print("\nO2O links in BPIC19: 0 (OCEL 1.0 format limitation)")
print("Object change history in BPIC19: 0 (OCEL 1.0 format limitation)")
conn.close()
print(f"\nSaved fast SQLite database to: {bpic_db}")