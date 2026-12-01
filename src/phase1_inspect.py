import sqlite3
import pm4py

# ==========================================================
# 1. INSPECT SAP P2P REFERENCE LOG (True OCEL 2.0 SQLite)
# ==========================================================
sap_path = "data/raw/procure_to_pay.sqlite"

print("--- [1] SQLite Tables inside procure_to_pay.sqlite ---")
conn = sqlite3.connect(sap_path)
tables = conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
).fetchall()
print([t[0] for t in tables])
conn.close()

print("\n--- [2] Loading SAP P2P via pm4py (OCEL 2.0) ---")
ocel_sap = pm4py.read_ocel2_sqlite(sap_path)

print("Object types:", ocel_sap.objects["ocel:type"].unique().tolist())
print(f"Total events:  {len(ocel_sap.events):,}")
print(f"Total objects: {len(ocel_sap.objects):,}")
print(f"Total E2O (event-to-object) links: {len(ocel_sap.relations):,}")

o2o_sap = getattr(ocel_sap, "o2o", None)
if o2o_sap is not None:
    print(f"Total O2O (object-to-object) links: {len(o2o_sap):,}")

obj_changes_sap = getattr(ocel_sap, "object_changes", None)
if obj_changes_sap is not None:
    print(f"Total object attribute changes:     {len(obj_changes_sap):,}")

print("\nSample EVENTS (what happened & when):")
print(ocel_sap.events.head(5))

print("\nSample OBJECTS (which documents exist):")
print(ocel_sap.objects.head(5))

print("\nSample E2O RELATIONS (which event touched which document):")
print(ocel_sap.relations.head(5))

if o2o_sap is not None and len(o2o_sap) > 0:
    print("\nSample O2O RELATIONS (which document links to which):")
    print(o2o_sap.head(5))


