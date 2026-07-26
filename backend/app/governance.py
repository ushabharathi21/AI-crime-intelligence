import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.future import select
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import User, Officer, FIRRecord, Suspect, AuditLog
from app.auth import get_current_user

logger = logging.getLogger("governance_router")

router = APIRouter(tags=["Governance & Auditing"])

# --- Helper role enforcement for audit logs ---
def require_audit_clearance(user: User):
    if user.role not in ["STATION_OFFICER", "SCRB_ADMIN"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Only Station Officer or SCRB Admin roles can read security audit registries."
        )

# --- Routes ---

@router.get("/dashboard/summary")
async def get_dashboard_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns counts of solved vs unsolved FIRs, broken down by district.
    Respects row-level jurisdiction scopes of the requesting officer.
    """
    query = select(FIRRecord)
    
    # Scoping enforcement
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR", "STATION_OFFICER"]:
        query = query.filter(FIRRecord.district == current_user.district)
    if current_user.role == "INVESTIGATOR":
        query = query.filter(FIRRecord.investigating_officer_id == current_user.officer_id)
    if current_user.role == "STATION_OFFICER" and current_user.station:
        query = query.filter(FIRRecord.station == current_user.station)
        
    res = await db.execute(query)
    firs = res.scalars().all()
    
    solved_statuses = ["Solved", "Chargesheet Filed", "Closed"]
    
    solved_count = len([f for f in firs if f.status in solved_statuses])
    unsolved_count = len([f for f in firs if f.status not in solved_statuses])
    
    # Group by district
    district_breakdown = {}
    for f in firs:
        dist = f.district
        if dist not in district_breakdown:
            district_breakdown[dist] = {"solved": 0, "unsolved": 0}
            
        if f.status in solved_statuses:
            district_breakdown[dist]["solved"] += 1
        else:
            district_breakdown[dist]["unsolved"] += 1
            
    return {
        "total_cases": len(firs),
        "solved_cases": solved_count,
        "unsolved_cases": unsolved_count,
        "district_breakdown": district_breakdown
    }


@router.get("/officers")
async def get_officers_list(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns the complete list of KSP officers.
    Used to populate the directory on the Governance page.
    """
    query = select(Officer)
    
    # District officers see directory scoped to their assigned district
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR"]:
        query = query.filter(Officer.district == current_user.district)
    elif current_user.role == "STATION_OFFICER" and current_user.station:
        query = query.filter(Officer.station == current_user.station)
        
    res = await db.execute(query)
    officers = res.scalars().all()
    
    # Pull active counts
    results = []
    for off in officers:
        # Load active case counts directly
        cases_res = await db.execute(
            select(FIRRecord).filter(
                FIRRecord.investigating_officer_id == off.id,
                FIRRecord.status == "Under Investigation"
            )
        )
        active_count = len(cases_res.scalars().all())
        
        results.append({
            "id": off.id,
            "name": off.name,
            "badge_no": off.badge_no,
            "rank": off.rank,
            "district": off.district,
            "station": off.station,
            "active_cases": active_count,
            "cases_solved": off.cases_solved
        })
        
    return results


@router.get("/officers/{officer_id}")
async def get_officer_profile(
    officer_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns full officer details, active caseload registry, and criticality score metrics.
    """
    # Load Officer
    off_res = await db.execute(select(Officer).filter(Officer.id == officer_id))
    officer = off_res.scalars().first()
    if not officer:
        raise HTTPException(status_code=404, detail="Officer not found in database.")
        
    # Jurisdiction check
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR"] and officer.district != current_user.district:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Officer profile is outside your jurisdiction scope."
        )
    if current_user.role == "STATION_OFFICER" and officer.station != current_user.station:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Officer profile is outside your station scope."
        )

    # Load Cases assigned to this officer
    cases_res = await db.execute(
        select(FIRRecord)
        .filter(FIRRecord.investigating_officer_id == officer_id)
        .order_by(FIRRecord.date_reported.desc())
    )
    assigned_cases = cases_res.scalars().all()
    
    solved_statuses = ["Solved", "Chargesheet Filed", "Closed"]
    active_cases = [c for c in assigned_cases if c.status not in solved_statuses]
    resolved_cases = [c for c in assigned_cases if c.status in solved_statuses]
    
    # --- Compute Criticality Score components ---
    # 1. Organized crime cases handled (cases with repeat offender suspects)
    # We query all suspects associated with the officer's case IDs
    org_crime_count = 0
    total_assigned = len(assigned_cases)
    
    if total_assigned > 0:
        assigned_case_ids = [c.id for c in assigned_cases]
        
        # Load suspects associated with these FIRs
        suspects_res = await db.execute(select(Suspect))
        all_suspects = suspects_res.scalars().all()
        
        for s in all_suspects:
            if s.linked_fir_ids:
                # Check if this suspect shares any case assigned to this officer
                shared_cases = set(s.linked_fir_ids).intersection(set(assigned_case_ids))
                # If they are repeat offender (more than 1 FIR overall) and involved in officer's case
                if shared_cases and len(s.linked_fir_ids) > 1:
                    org_crime_count += len(shared_cases)
                    
    # 2. Case Complexity score (Murder = 10, Robbery = 6, Cyber = 5, others = 3)
    complexity_weights = {"Murder": 10, "Robbery": 6, "Assault": 6, "Cybercrime": 5, "Cattle Theft": 3, "Theft": 3}
    total_complexity = 0
    for c in assigned_cases:
        total_complexity += complexity_weights.get(c.crime_type, 4)
        
    avg_complexity = total_complexity / max(total_assigned, 1)
    
    # 3. Resolution Rate
    res_rate = len(resolved_cases) / max(total_assigned, 1)
    
    # Weighted Score calculation:
    # (Org Cases * 15) + (Avg Complexity * 5) + (Res Rate * 30)
    score_sum = (org_crime_count * 15) + (avg_complexity * 5) + (res_rate * 30)
    criticality_score = int(min(98, max(10, score_sum))) # Normal range bounds
    
    # Active caseload response formatting
    active_payload = []
    for c in active_cases:
        active_payload.append({
            "id": c.id,
            "fir_no": c.fir_no,
            "crime_type": c.crime_type,
            "station": c.station,
            "date_reported": c.date_reported.strftime("%Y-%m-%d"),
            "status": c.status
        })
        
    # Resolved history payload
    resolved_payload = []
    for c in resolved_cases:
        resolved_payload.append({
            "id": c.id,
            "fir_no": c.fir_no,
            "crime_type": c.crime_type,
            "station": c.station,
            "date_resolved": c.date_reported.strftime("%Y-%m-%d"), # Approximation of closure date
            "status": c.status
        })

    return {
        "officer": {
            "id": officer.id,
            "name": officer.name,
            "badge_no": officer.badge_no,
            "rank": officer.rank,
            "district": officer.district,
            "station": officer.station,
            "cases_solved": officer.cases_solved,
            "cases_active": officer.cases_active
        },
        "criticality_metrics": {
            "criticality_score": criticality_score,
            "organized_crime_cases": org_crime_count,
            "average_complexity": round(avg_complexity, 1),
            "resolution_rate": int(res_rate * 100)
        },
        "active_cases": active_payload,
        "resolved_cases": resolved_payload
    }


@router.get("/audit/logs")
async def get_audit_logs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns audit logs from the DB. Only readable by STATION_OFFICER and SCRB_ADMIN.
    Station Officers see only audit entries for their own username and station.
    """
    require_audit_clearance(current_user)

    query = select(AuditLog).order_by(AuditLog.timestamp.desc())
    if current_user.role == "STATION_OFFICER":
        # Station officers see only their own audit trail
        query = query.filter(AuditLog.username == current_user.username)

    res = await db.execute(query.limit(100))
    logs = res.scalars().all()
    
    return [
        {
            "id": l.id,
            "username": l.username,
            "action": l.action,
            "timestamp": l.timestamp.isoformat(),
            "status": l.status,
            "action_type": l.action_type or "READ",
            "resource_accessed": l.resource_accessed or "UNKNOWN",
            "resource_id": l.resource_id
        }
        for l in logs
    ]
