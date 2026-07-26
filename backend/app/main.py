# KSP Crime Intelligence Platform — v2.1 — reload trigger 2026-07-26T22:03
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.config import settings
from app.database import engine, Base, SessionLocal, get_db
from app.models import User, AuditLog
from app.schemas import UserResponse, AuditLogResponse
from app.auth import router as auth_router, hash_password, get_current_user, RoleChecker
from app.analytics import router as analytics_router
from app.network import router as network_router
from app.predictive import router as predictive_router
from app.governance import router as governance_router
from app.chatbot import router as chatbot_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Step 1: Create all database tables ─────────────────────────
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # ── Step 2: Auto-seed full demo dataset if DB is empty ─────────
    # Check if data already exists — if officers table is empty, run full seed.
    # This means fresh DB → full seed automatically, no manual script needed.
    from app.models import Officer, FIRRecord
    async with SessionLocal() as db:
        officer_count = (await db.execute(select(Officer).limit(1))).scalars().first()
        fir_count = (await db.execute(select(FIRRecord).limit(1))).scalars().first()

        if not officer_count or not fir_count:
            print("[DB] Empty database detected. Running full demo seed automatically...")
            try:
                from app.seed import seed_data
                await seed_data(clear=False)
                print("[DB] ✅ Full demo dataset seeded successfully!")
            except Exception as e:
                print(f"[DB] ⚠️  Auto-seed encountered an error: {e}")
                import traceback
                traceback.print_exc()
                # Fall back to minimal user seeding so auth still works
                print("[DB] Falling back to minimal user seed...")
                async with SessionLocal() as fallback_db:
                    result = await fallback_db.execute(select(User).limit(1))
                    if not result.scalars().first():
                        from app.auth import hash_password as hp
                        fallback_db.add_all([
                            User(username="scrb_admin", hashed_password=hp("KspPassword123!"),
                                 email="admin@ksp.gov.in", phone="+91-9900000001",
                                 role="SCRB_ADMIN", district=None, station=None),
                            User(username="district_officer", hashed_password=hp("KspPassword123!"),
                                 email="district@ksp.gov.in", phone="+91-9900000002",
                                 role="DISTRICT_OFFICER", district="Bengaluru Urban", station="Koramangala PS"),
                            User(username="investigator", hashed_password=hp("KspPassword123!"),
                                 email="investigator@ksp.gov.in", phone="+91-9900000003",
                                 role="INVESTIGATOR", district="Bengaluru Urban", station="Indiranagar PS"),
                            User(username="station_officer", hashed_password=hp("KspPassword123!"),
                                 email="station@ksp.gov.in",   phone="+91-9900000004",
                                 role="STATION_OFFICER",       district="Bengaluru Urban",
                                 station="Koramangala PS",     officer_id=None),
                        ])
                        await fallback_db.commit()
        else:
            # Count and report what's in the DB
            from sqlalchemy import func
            n_officers = (await db.execute(select(func.count(Officer.id)))).scalar()
            n_firs = (await db.execute(select(func.count(FIRRecord.id)))).scalar()
            print(f"[DB] Existing data found: {n_officers} officers, {n_firs} FIRs. Skipping seed.")

    # ── Step 3: Live migration — rename auditor→station_officer ────
    # Runs on every startup so it self-heals even if the DB was seeded
    # before the role was renamed (no manual DB delete required).
    async with SessionLocal() as mig_db:
        from app.auth import hash_password as hp
        old_user = (await mig_db.execute(
            select(User).filter(User.username == "auditor")
        )).scalars().first()
        if old_user:
            print("[DB] Migration: renaming 'auditor' → 'station_officer'...")
            old_user.username = "station_officer"
            old_user.role     = "STATION_OFFICER"
            old_user.email    = "station@ksp.gov.in"
            old_user.district = "Bengaluru Urban"
            old_user.station  = "Koramangala PS"
            # Rehash password in case it was different
            old_user.hashed_password = hp("KspPassword123!")
            await mig_db.commit()
            print("[DB] Migration complete — station_officer account ready.")
        else:
            # Also ensure station_officer has the right password (in case of corruption)
            so_user = (await mig_db.execute(
                select(User).filter(User.username == "station_officer")
            )).scalars().first()
            if so_user:
                so_user.hashed_password = hp("KspPassword123!")
                so_user.role = "STATION_OFFICER"
                so_user.district = "Bengaluru Urban"
                so_user.station  = "Koramangala PS"
                await mig_db.commit()
                print("[DB] station_officer account verified OK.")

    print("[DB] Application startup complete.")
    yield


app = FastAPI(
    title="KSP Crime Intelligence & Analytical Platform",
    version="2.0.0",
    lifespan=lifespan
)

# CORS — must allow credentials for HttpOnly cookie refresh token flow
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router)
app.include_router(analytics_router)
app.include_router(network_router)
app.include_router(predictive_router)
app.include_router(governance_router)
app.include_router(chatbot_router)


# ── Shared endpoints (not in a sub-router) ─────────────────────────

@app.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Returns the authenticated user's profile."""
    return current_user


@app.get("/audit/logs", response_model=List[AuditLogResponse])
async def get_audit_logs(
    current_user: User = Depends(RoleChecker(["STATION_OFFICER", "SCRB_ADMIN"])),
    db: AsyncSession = Depends(get_db)
):
    """Returns audit logs. Restricted to SCRB_ADMIN and AUDITOR."""
    result = await db.execute(select(AuditLog).order_by(AuditLog.timestamp.desc()))
    logs = result.scalars().all()
    return logs
