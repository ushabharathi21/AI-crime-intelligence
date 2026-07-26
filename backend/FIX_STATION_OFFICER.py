"""
FIX_STATION_OFFICER.py
Run this ONCE from the backend folder:
    cd "c:\Users\USHA\OneDrive\Desktop\AI crime\backend"
    python FIX_STATION_OFFICER.py

What it does:
  1. Connects to ksp_db.db (SQLite) or the Postgres DB from .env
  2. Finds the user with username='auditor' (or station_officer)
  3. Renames / corrects it to station_officer with STATION_OFFICER role
  4. Prints the result so you can verify
"""

import asyncio
import sys
import os

# Make sure app package is importable
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy.future import select
from app.database import SessionLocal
from app.models import User
from app.auth import hash_password

PASSWORD = "KspPassword123!"

async def fix():
    print("=" * 55)
    print("  KSP Station Officer Account Fix")
    print("=" * 55)

    async with SessionLocal() as db:
        # 1. Check for old 'auditor' user
        result = await db.execute(select(User).filter(User.username == "auditor"))
        auditor = result.scalars().first()

        if auditor:
            print(f"  Found old 'auditor' user (id={auditor.id}). Migrating...")
            auditor.username         = "station_officer"
            auditor.role             = "STATION_OFFICER"
            auditor.email            = "station@ksp.gov.in"
            auditor.phone            = "+91-9900000004"
            auditor.district         = "Bengaluru Urban"
            auditor.station          = "Koramangala PS"
            auditor.hashed_password  = hash_password(PASSWORD)
            await db.commit()
            print("  ✅ Renamed 'auditor' → 'station_officer' successfully.")
        else:
            # 2. Check for existing station_officer
            result2 = await db.execute(select(User).filter(User.username == "station_officer"))
            so = result2.scalars().first()

            if so:
                print(f"  Found 'station_officer' (id={so.id}). Refreshing password + role...")
                so.hashed_password = hash_password(PASSWORD)
                so.role            = "STATION_OFFICER"
                so.district        = "Bengaluru Urban"
                so.station         = "Koramangala PS"
                so.email           = "station@ksp.gov.in"
                await db.commit()
                print("  ✅ station_officer account refreshed.")
            else:
                # 3. Create from scratch
                print("  No auditor or station_officer found. Creating fresh account...")
                new_user = User(
                    username        = "station_officer",
                    hashed_password = hash_password(PASSWORD),
                    email           = "station@ksp.gov.in",
                    phone           = "+91-9900000004",
                    role            = "STATION_OFFICER",
                    district        = "Bengaluru Urban",
                    station         = "Koramangala PS",
                )
                db.add(new_user)
                await db.commit()
                print("  ✅ station_officer account created from scratch.")

        # 4. Final verification — print all 4 demo users
        print()
        print("  Current demo accounts in database:")
        print("  " + "-" * 50)
        all_users = (await db.execute(select(User))).scalars().all()
        for u in all_users:
            print(f"  [{u.role:20s}]  {u.username:25s}  {u.district or 'ALL':20s}  {u.station or '-'}")

    print()
    print("  Done. Try logging in as station_officer / KspPassword123!")
    print("=" * 55)

asyncio.run(fix())
