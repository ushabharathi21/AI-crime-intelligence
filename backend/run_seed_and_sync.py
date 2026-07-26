"""
KSP Platform — Full Data Bootstrap Runner
==========================================
Fixes root cause: ensures seed.py writes to the SAME database file
that uvicorn reads. Wipes old DB, seeds fresh data, syncs Neo4j,
and runs a full count verification.

Usage (from the backend/ directory):
    python run_seed_and_sync.py

Then restart uvicorn:
    uvicorn app.main:app --reload --port 8000 --host 0.0.0.0
"""
import asyncio
import sys
import os

# ── CRITICAL: Set cwd to backend/ so relative SQLite path matches uvicorn ──
# When uvicorn starts from backend/, it resolves `./ksp_db.db` relative
# to backend/. This script must do the same.
backend_dir = os.path.abspath(os.path.dirname(__file__))
os.chdir(backend_dir)
sys.path.insert(0, backend_dir)

print("=" * 65)
print("  KSP Crime Intelligence Platform — Full Data Bootstrap")
print("=" * 65)

# ── Step 0: Show which DB file will be used ─────────────────────────
from app.config import settings
db_url = settings.DATABASE_URL
print(f"\n[DB] Connection string: {db_url}")

if "sqlite" in db_url:
    # Extract path from sqlite+aiosqlite:///./ksp_db.db
    db_rel = db_url.split("///")[-1]
    db_path = os.path.abspath(os.path.join(backend_dir, db_rel.lstrip("./")))
    print(f"[DB] Resolved SQLite file: {db_path}")
    if os.path.exists(db_path):
        size_kb = os.path.getsize(db_path) / 1024
        print(f"[DB] Existing DB found ({size_kb:.1f} KB) — will be deleted and recreated.")
    else:
        print("[DB] No existing DB — fresh file will be created.")
else:
    db_path = None
    print("[DB] Using non-SQLite database (Postgres/etc). Seed will run against configured DB.")

print()

# ── Step 1: Delete old SQLite DB ────────────────────────────────────
if db_path and os.path.exists(db_path):
    os.remove(db_path)
    print(f"[1/4] ✓ Removed stale SQLite DB.")
else:
    print(f"[1/4] ✓ No stale DB to remove.")

# ── Step 2: Run seed ─────────────────────────────────────────────────
print("\n[2/4] Running seed_data()...")
print("-" * 65)
from app.seed import seed_data
asyncio.run(seed_data())
print("-" * 65)
print("[2/4] ✓ Seed complete.")

# ── Step 3: Verify counts ────────────────────────────────────────────
print("\n[3/4] Verifying row counts in database...")
print("-" * 65)

import datetime
from sqlalchemy.future import select
from sqlalchemy import func
from app.database import SessionLocal
from app.models import User, Officer, FIRRecord, Suspect, Victim, MOPattern, AuditLog

async def run_verify():
    async with SessionLocal() as db:
        counts = {
            "Officers":    (await db.execute(select(func.count(Officer.id)))).scalar(),
            "FIR Records": (await db.execute(select(func.count(FIRRecord.id)))).scalar(),
            "Suspects":    (await db.execute(select(func.count(Suspect.id)))).scalar(),
            "Victims":     (await db.execute(select(func.count(Victim.id)))).scalar(),
            "MO Patterns": (await db.execute(select(func.count(MOPattern.id)))).scalar(),
            "Users":       (await db.execute(select(func.count(User.id)))).scalar(),
            "Audit Logs":  (await db.execute(select(func.count(AuditLog.id)))).scalar(),
        }
        expected = {
            "Officers": 15, "FIR Records": 300, "Suspects": 80,
            "Victims": 300, "MO Patterns": 80, "Users": 4, "Audit Logs": 50,
        }

        print(f"  {'Table':<18} {'Count':>7}  {'Status':>8}")
        print(f"  {'-'*18} {'-'*7}  {'-'*8}")
        all_ok = True
        for name, cnt in counts.items():
            exp = expected[name]
            ok = cnt >= exp
            sym = "✅" if ok else "❌"
            if not ok:
                all_ok = False
            print(f"  {sym} {name:<16} {cnt:>7}  (exp ≥{exp})")

        # District breakdown
        print("\n  FIRs by district:")
        districts = ["Bengaluru Urban","Mysuru","Mangaluru","Belagavi","Kalaburagi"]
        for d in districts:
            cnt = (await db.execute(
                select(func.count(FIRRecord.id)).filter(FIRRecord.district == d)
            )).scalar()
            bar = "█" * max(1, cnt // 6)
            print(f"    {d:<22} {cnt:>4}  {bar}")

        # Status split
        print("\n  FIRs by status:")
        for st in ["Solved","Chargesheet Filed","Under Investigation","Closed"]:
            cnt = (await db.execute(
                select(func.count(FIRRecord.id)).filter(FIRRecord.status == st)
            )).scalar()
            fir_total = counts["FIR Records"]
            pct = cnt / max(fir_total, 1) * 100
            print(f"    {st:<26} {cnt:>4} ({pct:.1f}%)")

        # 30-day trend spikes
        now = datetime.datetime.utcnow()
        thirty_ago = now - datetime.timedelta(days=30)
        print("\n  30-day emerging trend check:")
        for district, crime in [("Bengaluru Urban","Chain Snatching"),("Mysuru","Vehicle Theft"),("Belagavi","Cattle Theft")]:
            recent = (await db.execute(select(func.count(FIRRecord.id)).filter(
                FIRRecord.district == district,
                FIRRecord.crime_type == crime,
                FIRRecord.date_of_offence >= thirty_ago
            ))).scalar()
            sym = "✅" if recent >= 3 else "⚠️ "
            print(f"    {sym} {district} — {crime}: {recent} in last 30 days")

        # Repeat offenders
        suspects_all = (await db.execute(select(Suspect))).scalars().all()
        repeat_cnt = sum(1 for s in suspects_all if s.linked_fir_ids and len(s.linked_fir_ids) > 1)
        sym = "✅" if repeat_cnt >= 12 else "❌"
        print(f"\n  {sym} Repeat offenders (≥2 FIRs): {repeat_cnt} (expected ≥12)")

        return all_ok

all_pass = asyncio.run(run_verify())
print("-" * 65)

# ── Step 4: Neo4j Sync ───────────────────────────────────────────────
print("\n[4/4] Running Neo4j sync...")
print("-" * 65)
from app.sync_to_neo4j import get_sqlite_data, sync_data

async def run_sync():
    firs, suspects, victims = await get_sqlite_data()
    return sync_data(firs, suspects, victims)

neo4j_ok = asyncio.run(run_sync())
print("-" * 65)
if neo4j_ok:
    print("[4/4] ✓ Neo4j sync complete.")
else:
    print("[4/4] ⚠️  Neo4j sync skipped (Neo4j not running).")
    print("          Suspect Network and Syndicates will use SQLite fallback.")

# ── Final Summary ────────────────────────────────────────────────────
print()
print("=" * 65)
if all_pass:
    print("  ✅  BOOTSTRAP COMPLETE")
else:
    print("  ⚠️   BOOTSTRAP DONE WITH WARNINGS — check table counts above")

print()
print("  Next steps:")
print("    1. Restart backend: uvicorn app.main:app --reload --port 8000 --host 0.0.0.0")
print("    2. Frontend:        cd ../frontend && npm run dev")
print("    3. Open:            http://localhost:5173")
print()
print("  Demo login:")
print("    Click any role button on the login page, then")
print("    click [Initiate Verification], choose Email,")
print("    then click [⚡ Auto-fill Demo OTP] → [Authorize Access]")
print()
print("  All accounts use password: KspPassword123!")
print("=" * 65)
