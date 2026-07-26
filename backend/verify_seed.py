import asyncio
from sqlalchemy.future import select
from sqlalchemy import func
from app.database import SessionLocal
from app.models import User, Officer, FIRRecord, Suspect, Victim, MOPattern, AuditLog

async def verify():
    print("[VERIFY] Verifying database seeding results...")
    async with SessionLocal() as db:
        # Check counts
        officer_count = (await db.execute(select(func.count(Officer.id)))).scalar()
        fir_count = (await db.execute(select(func.count(FIRRecord.id)))).scalar()
        suspect_count = (await db.execute(select(func.count(Suspect.id)))).scalar()
        victim_count = (await db.execute(select(func.count(Victim.id)))).scalar()
        mo_count = (await db.execute(select(func.count(MOPattern.id)))).scalar()
        user_count = (await db.execute(select(func.count(User.id)))).scalar()
        audit_count = (await db.execute(select(func.count(AuditLog.id)))).scalar()

        print(f"Counts in Database:")
        print(f"  Officers: {officer_count} (Expected: 15)")
        print(f"  FIR Records: {fir_count} (Expected: 300)")
        print(f"  Suspects: {suspect_count} (Expected: 80)")
        print(f"  Victims: {victim_count} (Expected: 300)")
        print(f"  MO Patterns: {mo_count} (Expected: 80)")
        print(f"  Users: {user_count} (Expected: 4)")
        print(f"  Audit Logs: {audit_count} (Expected: 50+)")

        assert officer_count == 15
        assert fir_count == 300
        assert suspect_count == 80
        assert victim_count == 300
        assert user_count == 4
        assert audit_count >= 50

        # Verify geographical distributions
        print("\nDistribution of FIRs by District:")
        districts = ["Bengaluru Urban", "Mysuru", "Mangaluru", "Belagavi", "Kalaburagi"]
        for d in districts:
            cnt = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == d))).scalar()
            print(f"  {d}: {cnt} FIRs")

        # Verify the temporal crime spikes in the last 60 days
        import datetime
        now = datetime.datetime.utcnow()
        sixty_days_ago = now - datetime.timedelta(days=60)

        print("\nVerifying last 60-day crime spikes:")
        
        # Bengaluru Urban Cybercrime
        bu_total = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == "Bengaluru Urban", FIRRecord.date_of_offence >= sixty_days_ago))).scalar()
        bu_cyber = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == "Bengaluru Urban", FIRRecord.date_of_offence >= sixty_days_ago, FIRRecord.crime_type == "Cybercrime"))).scalar()
        print(f"  Bengaluru Urban Cybercrime: {bu_cyber}/{bu_total} ({bu_cyber/bu_total*100:.1f}%)" if bu_total > 0 else "  Bengaluru Urban Cybercrime: No cases in last 60 days")

        # Belagavi Cattle Theft
        bg_total = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == "Belagavi", FIRRecord.date_of_offence >= sixty_days_ago))).scalar()
        bg_cattle = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == "Belagavi", FIRRecord.date_of_offence >= sixty_days_ago, FIRRecord.crime_type == "Cattle Theft"))).scalar()
        print(f"  Belagavi Cattle Theft: {bg_cattle}/{bg_total} ({bg_cattle/bg_total*100:.1f}%)" if bg_total > 0 else "  Belagavi Cattle Theft: No cases in last 60 days")

        # Mysuru Theft
        my_total = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == "Mysuru", FIRRecord.date_of_offence >= sixty_days_ago))).scalar()
        my_theft = (await db.execute(select(func.count(FIRRecord.id)).filter(FIRRecord.district == "Mysuru", FIRRecord.date_of_offence >= sixty_days_ago, FIRRecord.crime_type == "Theft"))).scalar()
        print(f"  Mysuru Theft: {my_theft}/{my_total} ({my_theft/my_total*100:.1f}%)" if my_total > 0 else "  Mysuru Theft: No cases in last 60 days")

        # Verify Repeat Offenders (suspects with >1 linked FIRs)
        suspects_res = await db.execute(select(Suspect))
        suspects = suspects_res.scalars().all()
        repeat_offenders_count = 0
        for s in suspects:
            if s.linked_fir_ids and len(s.linked_fir_ids) > 1:
                repeat_offenders_count += 1
        print(f"\nRepeat Offenders in Database: {repeat_offenders_count} (Expected: 15)")
        assert repeat_offenders_count == 15

    print("\n[SUCCESS] Database seeding verified successfully!")

if __name__ == "__main__":
    asyncio.run(verify())
