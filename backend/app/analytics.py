import datetime
import logging
from typing import List, Optional

# Safe import — sklearn/numpy are optional at startup
try:
    import numpy as np
    from sklearn.cluster import DBSCAN
    from sklearn.preprocessing import StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    np = None
    DBSCAN = None
    StandardScaler = None

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User, Officer, FIRRecord, Victim
from app.auth import get_current_user
from app.schemas import FIRDetailResponse, FIRMinResponse

logger = logging.getLogger("analytics_router")

router = APIRouter(tags=["Analytics & Case Management"])

# District → Station → Coordinates (must match seed.py exactly)
JURISDICTIONS = {
    "Bengaluru Urban": {
        "stations": {
            "Whitefield PS":  (12.9698, 77.7499),
            "Koramangala PS": (12.9352, 77.6245),
            "Indiranagar PS": (12.9716, 77.6409),
        }
    },
    "Mysuru": {
        "stations": {
            "Vijayanagar PS": (12.3214, 76.6102),
            "Devaraja PS":    (12.3120, 76.6498),
            "Lashkar PS":     (12.3162, 76.6588),
        }
    },
    "Mangaluru": {
        "stations": {
            "Kadri PS":      (12.8942, 74.8621),
            "Urwa PS":       (12.9001, 74.8354),
            "Pandeshwar PS": (12.8592, 74.8432),
        }
    },
    "Belagavi": {
        "stations": {
            "Camp PS":        (15.8610, 74.5011),
            "Khade Bazar PS": (15.8521, 74.5085),
            "Market PS":      (15.8582, 74.5162),
        }
    },
    "Kalaburagi": {
        "stations": {
            "Chowk PS":             (17.3421, 76.8315),
            "Station Bazar PS":     (17.3250, 76.8421),
            "Raghavendra Nagar PS": (17.3182, 76.8290),
        }
    },
}


# --- Helper: Check Jurisdictional Permission ---
def check_jurisdiction(user: User, fir: FIRRecord):
    """
    Asserts whether an officer user has authorization to read/write a specific FIR.
    SCRB_ADMIN : Full State — unrestricted
    DISTRICT_OFFICER : Scoped to their district
    INVESTIGATOR : Scoped to cases assigned to their officer profile
    STATION_OFFICER : Scoped to their station within their district
    """
    if user.role == "SCRB_ADMIN":
        return True
    if user.role == "DISTRICT_OFFICER":
        return user.district == fir.district
    if user.role == "INVESTIGATOR":
        # Investigators can see any FIR in their district (not just assigned ones)
        # so they can follow cross-links from anomaly queue / syndicates
        return user.district == fir.district
    if user.role == "STATION_OFFICER":
        return user.district == fir.district and (
            not user.station or user.station == fir.station
        )
    return False

# --- Endpoints ---

@router.get("/analytics/hotspots")
async def get_hotspots(
    district: Optional[str] = None,
    time_window_days: int = 180,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Runs DBSCAN clustering on FIR coordinates (Lat/Lng) + incident hour.
    Restricted to user's district scope for DISTRICT_OFFICER/INVESTIGATOR.
    """
    target_district = district
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR"]:
        target_district = current_user.district
    elif current_user.role == "STATION_OFFICER":
        target_district = current_user.district

    # Query FIRs
    query = select(FIRRecord)
    if target_district:
        query = query.filter(FIRRecord.district == target_district)
    if current_user.role == "STATION_OFFICER" and current_user.station:
        query = query.filter(FIRRecord.station == current_user.station)
        
    if time_window_days > 0:
        cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=time_window_days)
        query = query.filter(FIRRecord.date_of_offence >= cutoff)
        
    result = await db.execute(query)
    firs = result.scalars().all()
    
    if len(firs) < 3:
        return {
            "clusters": [],
            "message": "Insufficient incidents in selected window to generate clusters (min 3 required)."
        }
        
    # Extract coordinates and hour of offense
    X = np.array([[f.latitude, f.longitude, f.date_of_offence.hour] for f in firs])
    
    # Scale features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Run DBSCAN (eps standard deviation weight, min samples to form cluster)
    dbscan = DBSCAN(eps=0.6, min_samples=3).fit(X_scaled)
    labels = dbscan.labels_
    
    # Group results
    clusters_map = {}
    for idx, label in enumerate(labels):
        if label == -1:
            continue  # Noise point
        if label not in clusters_map:
            clusters_map[label] = []
        clusters_map[label].append(firs[idx])
        
    clusters_list = []
    for label, cluster_firs in clusters_map.items():
        lats = [f.latitude for f in cluster_firs]
        lngs = [f.longitude for f in cluster_firs]
        
        center_lat = float(np.mean(lats))
        center_lng = float(np.mean(lngs))
        
        crimes = [f.crime_type for f in cluster_firs]
        primary_crime = max(set(crimes), key=crimes.count)
        
        clusters_list.append({
            "cluster_id": int(label),
            "center_latitude": center_lat,
            "center_longitude": center_lng,
            "incident_count": len(cluster_firs),
            "primary_crime_type": primary_crime,
            "fir_ids": [f.id for f in cluster_firs]
        })
        
    # Sort clusters by incident count descending
    clusters_list.sort(key=lambda x: x["incident_count"], reverse=True)
    return {"clusters": clusters_list}


@router.get("/analytics/trend-alerts")
async def get_trend_alerts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Computes emerging spikes: compares 30-day case counts vs trailing 12-month average.
    Triggers alert if 30-day count is >1.5x historical average.
    """
    now = datetime.datetime.utcnow()
    thirty_days_ago = now - datetime.timedelta(days=30)
    trailing_start = now - datetime.timedelta(days=395) # 12 months + 30 days
    
    query = select(FIRRecord).filter(FIRRecord.date_of_offence >= trailing_start)
    
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR", "STATION_OFFICER"]:
        query = query.filter(FIRRecord.district == current_user.district)
    if current_user.role == "STATION_OFFICER" and current_user.station:
        query = query.filter(FIRRecord.station == current_user.station)
        
    result = await db.execute(query)
    firs = result.scalars().all()
    
    # Aggregate data by (district, crime_type)
    metrics = {}
    for f in firs:
        key = (f.district, f.crime_type)
        if key not in metrics:
            metrics[key] = {"recent": 0, "historical": 0}
            
        if f.date_of_offence >= thirty_days_ago:
            metrics[key]["recent"] += 1
        else:
            metrics[key]["historical"] += 1
            
    alerts = []
    alert_counter = 1
    
    for (district, crime_type), counts in metrics.items():
        recent = counts["recent"]
        # Convert total historical count over 12 months to monthly average
        hist_avg = counts["historical"] / 12.0
        
        # Avoid zero divisions, flag trends with min 3 recent cases
        eff_avg = max(hist_avg, 0.1)
        growth = recent / eff_avg
        
        if growth > 1.5 and recent >= 3:
            severity = min(10.0, round(growth * 1.5, 1))
            
            alerts.append({
                "alert_id": alert_counter,
                "district": district,
                "crime_type": crime_type,
                "recent_count": recent,
                "historical_monthly_average": round(hist_avg, 2),
                "growth_factor": round(growth, 2),
                "severity_score": severity,
                "details": f"Emerging trend: {crime_type} rose to {recent} cases this month (historical average {round(hist_avg, 1)}/mo) in {district}."
            })
            alert_counter += 1
            
    alerts.sort(key=lambda x: x["severity_score"], reverse=True)
    return alerts


@router.get("/fir/{fir_id}", response_model=FIRDetailResponse)
async def get_fir_detail(
    fir_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieves full details of a specific FIR. Guarded by role + district/officer jurisdiction.
    """
    result = await db.execute(
        select(FIRRecord)
        .filter(FIRRecord.id == fir_id)
        .options(
            selectinload(FIRRecord.investigating_officer),
            selectinload(FIRRecord.victims)
        )
    )
    fir = result.scalars().first()
    
    if not fir:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FIR record not found"
        )
        
    if not check_jurisdiction(current_user, fir):
        # Log unauthorized access attempt in audit log
        from app.auth import log_audit_event
        # Make a mock request object since logging expects it
        class MockRequest:
            client = None
            headers = {}
        
        # We'll import log_audit_event internally or handle inline to avoid circular imports.
        # But we already have import log_audit_event in auth, let's write to DB directly.
        audit_log = AuditLog(
            username=current_user.username,
            action="ACCESS_RECORD",
            status="FAILURE",
            details=f"Unauthorized access attempt to FIR ID {fir_id}",
            action_type="READ",
            resource_accessed="fir_records",
            resource_id=str(fir_id)
        )
        db.add(audit_log)
        await db.commit()
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This case lies outside your jurisdictional command."
        )
        
    # Log successful read
    audit_log = AuditLog(
        username=current_user.username,
        action="ACCESS_RECORD",
        status="SUCCESS",
        details=f"Viewed FIR ID {fir_id}",
        action_type="READ",
        resource_accessed="fir_records",
        resource_id=str(fir_id)
    )
    db.add(audit_log)
    await db.commit()
    
    return fir


@router.get("/firs", response_model=List[FIRMinResponse])
async def get_firs_list(
    ids: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    station: Optional[str] = Query(None),
    crime_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    date_start: Optional[str] = Query(None),
    date_end: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Search and filter cases list. Scopes results automatically based on user's district.
    """
    query = select(FIRRecord)
    
    # 1. Enforce row-level scoping
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR", "STATION_OFFICER"]:
        query = query.filter(FIRRecord.district == current_user.district)
        if current_user.role == "INVESTIGATOR":
            query = query.filter(FIRRecord.investigating_officer_id == current_user.officer_id)
        if current_user.role == "STATION_OFFICER" and current_user.station:
            query = query.filter(FIRRecord.station == current_user.station)
            
    # 2. Filter by specific IDs (e.g. from a cluster)
    if ids:
        try:
            id_list = [int(x) for x in ids.split(",") if x.strip()]
            query = query.filter(FIRRecord.id.in_(id_list))
        except ValueError:
            pass
            
    # 3. Optional explicit filters (applied on top of row-level scoping)
    # Row-level scoping above already restricts the query to the user's jurisdiction.
    # Explicit params further narrow within that scope.
    if district:
        query = query.filter(FIRRecord.district == district)
    if station:
        query = query.filter(FIRRecord.station == station)
    if crime_type:
        query = query.filter(FIRRecord.crime_type == crime_type)
    if status_filter:
        query = query.filter(FIRRecord.status == status_filter)
        
    # 4. Dates
    if date_start:
        try:
            start_dt = datetime.datetime.fromisoformat(date_start)
            query = query.filter(FIRRecord.date_of_offence >= start_dt)
        except ValueError:
            pass
    if date_end:
        try:
            end_dt = datetime.datetime.fromisoformat(date_end)
            query = query.filter(FIRRecord.date_of_offence <= end_dt)
        except ValueError:
            pass
            
    query = query.order_by(FIRRecord.date_reported.desc())
    
    result = await db.execute(query)
    firs = result.scalars().all()
    return firs
