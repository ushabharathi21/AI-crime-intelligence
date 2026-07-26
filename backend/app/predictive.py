import datetime
import logging
from typing import List, Optional, Dict, Any

# Safe import — sklearn/numpy are optional at startup
try:
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    np = None
    LogisticRegression = None
    IsolationForest = None
    StandardScaler = None

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User, FIRRecord, Suspect, AuditLog
from app.auth import get_current_user
from app.schemas import FIRMinResponse

logger = logging.getLogger("predictive_router")

router = APIRouter(prefix="/predictive", tags=["AI Predictive Analysis"])

# ── District → Station → Coordinates (matches seed.py exactly) ─────────────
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
            "Kadri PS":       (12.8942, 74.8621),
            "Urwa PS":        (12.9001, 74.8354),
            "Pandeshwar PS":  (12.8592, 74.8432),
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
            "Chowk PS":               (17.3421, 76.8315),
            "Station Bazar PS":       (17.3250, 76.8421),
            "Raghavendra Nagar PS":   (17.3182, 76.8290),
        }
    },
}

# Flat lookup: station name → coordinates
STATIONS_COORDS = {
    st: coords
    for dist_data in JURISDICTIONS.values()
    for st, coords in dist_data["stations"].items()
}

ALL_CRIME_TYPES = [
    "Chain Snatching", "Vehicle Theft", "Cybercrime", "Cattle Theft",
    "Murder", "Assault", "Robbery", "Burglary", "Theft"
]


def compute_risk_scores_manual(
    firs: List, suspects: List, stations: Dict[str, tuple]
) -> List[Dict]:
    """
    Pure-Python risk scoring — works even without sklearn.
    Uses weighted feature scoring instead of LogisticRegression.
    """
    now = datetime.datetime.utcnow()
    thirty_days_ago = now - datetime.timedelta(days=30)
    ninety_days_ago = now - datetime.timedelta(days=90)

    # Repeat offender → linked stations
    repeat_station_hits: Dict[str, int] = {}
    for s in suspects:
        if s.linked_fir_ids and len(s.linked_fir_ids) > 1:
            # Find which stations their linked FIRs belong to
            fir_map = {f.id: f.station for f in firs}
            for fid in s.linked_fir_ids:
                st = fir_map.get(fid)
                if st:
                    repeat_station_hits[st] = repeat_station_hits.get(st, 0) + 1

    results = []
    for st, (lat, lng) in stations.items():
        st_firs_all    = [f for f in firs if f.station == st]
        st_firs_30     = [f for f in st_firs_all if f.date_of_offence >= thirty_days_ago]
        st_firs_90     = [f for f in st_firs_all if f.date_of_offence >= ninety_days_ago]

        total           = len(st_firs_all)
        recent          = len(st_firs_30)
        medium          = len(st_firs_90)
        hist_monthly    = total / max(18.0, 1)
        growth_ratio    = recent / max(hist_monthly, 0.5)
        repeat_offender_score = repeat_station_hits.get(st, 0)

        # Violent crime ratio
        violent  = len([f for f in st_firs_30 if f.crime_type in ("Murder", "Robbery", "Assault", "Chain Snatching")])
        v_ratio  = violent / max(recent, 1)

        # Unsolved ratio (recent)
        unsolved = len([f for f in st_firs_30 if f.status == "Under Investigation"])
        u_ratio  = unsolved / max(recent, 1)

        # Weighted risk formula
        score = (
            min(recent * 4, 35)          # density weight    → max 35
            + min(growth_ratio * 12, 25) # growth weight     → max 25
            + min(repeat_offender_score * 5, 20)  # repeat offenders → max 20
            + min(v_ratio * 15, 15)      # violent crime     → max 15
            + min(u_ratio * 5, 5)        # unsolved rate     → max 5
        )
        risk_score = max(5, min(98, int(score)))

        # Contributing factors (human-readable, sorted by contribution)
        factors = []
        if growth_ratio > 1.5:
            pct = int((growth_ratio - 1) * 100)
            factors.append(f"{pct}% month-over-month increase in reported incidents at this station.")
        if repeat_offender_score > 0:
            factors.append(f"{repeat_offender_score} known repeat offender(s) linked to cases at this station.")
        if v_ratio > 0.3:
            factors.append(f"High violent crime ratio ({int(v_ratio*100)}% of recent cases are violent offences).")
        if u_ratio > 0.5:
            factors.append(f"High unsolved case rate — {int(u_ratio*100)}% of recent incidents remain under investigation.")
        if recent >= 5:
            factors.append(f"{recent} incident(s) reported in last 30 days (above district average).")
        if not factors:
            factors.append("Baseline risk — no significant spikes detected in this precinct.")

        results.append({
            "station": st,
            "latitude": lat,
            "longitude": lng,
            "risk_score": risk_score,
            "contributing_factors": factors[:4],  # top 4 factors
            "recent_incidents": recent,
            "growth_ratio": round(growth_ratio, 2),
        })

    results.sort(key=lambda x: x["risk_score"], reverse=True)
    return results


def train_and_score_sklearn(
    firs: List, suspects: List, stations: Dict[str, tuple]
) -> List[Dict]:
    """
    sklearn LogisticRegression risk scoring with full explainability.
    Falls back to compute_risk_scores_manual() if training fails.
    """
    now = datetime.datetime.utcnow()
    thirty_days_ago = now - datetime.timedelta(days=30)

    # Repeat offender → station hits
    repeat_station_hits: Dict[str, int] = {}
    for s in suspects:
        if s.linked_fir_ids and len(s.linked_fir_ids) > 1:
            fir_map = {f.id: f.station for f in firs}
            for fid in s.linked_fir_ids:
                st = fir_map.get(fid)
                if st:
                    repeat_station_hits[st] = repeat_station_hits.get(st, 0) + 1

    all_station_names = list(stations.keys())

    # ── Build training data: 12 months × all stations ──────────────
    X_train, y_train = [], []

    for month_offset in range(1, 13):
        p_end   = now - datetime.timedelta(days=month_offset * 30)
        p_start = p_end - datetime.timedelta(days=30)
        firs_in_period = [f for f in firs if p_start <= f.date_of_offence < p_end]

        for st in all_station_names:
            st_firs   = [f for f in firs_in_period if f.station == st]
            density   = len(st_firs)
            total_st  = len([f for f in firs if f.station == st])
            hist_avg  = total_st / 18.0

            chain_r   = len([f for f in st_firs if f.crime_type == "Chain Snatching"]) / max(density, 1)
            vehicle_r = len([f for f in st_firs if f.crime_type == "Vehicle Theft"])   / max(density, 1)
            violent_r = len([f for f in st_firs if f.crime_type in ("Murder","Robbery","Assault")]) / max(density, 1)
            growth    = density / max(hist_avg, 0.5)
            rep_score = repeat_station_hits.get(st, 0) * 0.1

            X_train.append([density, growth, chain_r, vehicle_r, violent_r, rep_score])
            y_train.append(1 if density > hist_avg * 1.3 else 0)

    X_arr = np.array(X_train, dtype=float)
    y_arr = np.array(y_train, dtype=int)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_arr)

    # Guard: LogisticRegression needs at least 2 classes
    unique_classes = np.unique(y_arr)
    if len(unique_classes) < 2:
        logger.warning("Training labels are single-class — falling back to manual scorer.")
        return compute_risk_scores_manual(firs, suspects, stations)

    model = LogisticRegression(random_state=42, max_iter=500)
    model.fit(X_scaled, y_arr)

    feature_labels = [
        "High historical incident density in this precinct",
        "Short-term growth spike (last 30 days vs 18-month average)",
        "Rising chain-snatching / mobile theft ratio",
        "Rising vehicle theft concentration in precinct",
        "High violent crime proportion (Murder/Robbery/Assault)",
        "Active repeat offender(s) linked to cases in this area",
    ]

    # ── Predict for each station ─────────────────────────────────
    results = []
    for st, (lat, lng) in stations.items():
        st_firs_all    = [f for f in firs if f.station == st]
        st_firs_recent = [f for f in st_firs_all if f.date_of_offence >= thirty_days_ago]

        density   = len(st_firs_recent)
        total_st  = len(st_firs_all)
        hist_avg  = total_st / 18.0
        chain_r   = len([f for f in st_firs_recent if f.crime_type == "Chain Snatching"]) / max(density, 1)
        vehicle_r = len([f for f in st_firs_recent if f.crime_type == "Vehicle Theft"])   / max(density, 1)
        violent_r = len([f for f in st_firs_recent if f.crime_type in ("Murder","Robbery","Assault")]) / max(density, 1)
        growth    = density / max(hist_avg, 0.5)
        rep_score = repeat_station_hits.get(st, 0) * 0.1

        feat = np.array([[density, growth, chain_r, vehicle_r, violent_r, rep_score]], dtype=float)
        feat_scaled = scaler.transform(feat)

        # Probability of high-risk class
        prob = model.predict_proba(feat_scaled)[0][1]  # P(class=1)
        risk_score = max(5, min(98, int(prob * 100)))

        # Top contributing factors via coefficient * scaled feature
        coef = model.coef_[0]
        contributions = feat_scaled[0] * coef
        top_indices = np.argsort(contributions)[::-1][:3]
        contributing_factors = [feature_labels[i] for i in top_indices if contributions[i] > 0]

        # Supplement with data-driven context if factor list is short
        if density > 0 and len(contributing_factors) < 2:
            contributing_factors.append(f"{density} incident(s) reported in the last 30 days.")
        if not contributing_factors:
            contributing_factors.append("Baseline risk — no significant anomalies detected.")

        results.append({
            "station": st,
            "latitude": lat,
            "longitude": lng,
            "risk_score": risk_score,
            "contributing_factors": contributing_factors,
            "recent_incidents": density,
            "growth_ratio": round(growth, 2),
        })

    results.sort(key=lambda x: x["risk_score"], reverse=True)
    return results


# ── Routes ──────────────────────────────────────────────────────────────────

@router.get("/risk-scores")
async def get_risk_scores(
    district: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns explainable risk scores (0–100) per police station in the
    selected district. Uses LogisticRegression when sklearn is available,
    falls back to a pure-Python weighted scorer otherwise.
    """
    # Enforce jurisdiction scoping
    target_district = district
    if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR", "STATION_OFFICER"]:
        target_district = current_user.district

    if not target_district:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A district parameter is required."
        )

    if target_district not in JURISDICTIONS:
        raise HTTPException(
            status_code=404,
            detail=f"District '{target_district}' is not mapped in the station registry."
        )

    # Load data
    firs_res     = await db.execute(select(FIRRecord))
    firs         = firs_res.scalars().all()
    sus_res      = await db.execute(select(Suspect))
    suspects     = sus_res.scalars().all()

    stations = JURISDICTIONS[target_district]["stations"]

    try:
        if SKLEARN_AVAILABLE:
            results = train_and_score_sklearn(firs, suspects, stations)
        else:
            logger.warning("sklearn not installed — using manual risk scorer.")
            results = compute_risk_scores_manual(firs, suspects, stations)
    except Exception as e:
        logger.error(f"Risk scoring failed: {e}", exc_info=True)
        # Final fallback — always return something rather than a 500
        try:
            results = compute_risk_scores_manual(firs, suspects, stations)
        except Exception as e2:
            logger.error(f"Manual fallback also failed: {e2}", exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=f"Risk scoring failed: {str(e)}"
            )

    return results


@router.get("/anomaly-queue")
async def get_anomaly_queue(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Runs IsolationForest over FIR incident vectors.
    Falls back to rule-based anomaly detection if sklearn is unavailable.
    """
    result = await db.execute(select(FIRRecord))
    firs = result.scalars().all()

    if len(firs) < 10:
        return []

    crime_map = {name: idx for idx, name in enumerate(ALL_CRIME_TYPES)}

    # Row-level scoping
    user_district = (
        current_user.district
        if current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR", "STATION_OFFICER"]
        else None
    )
    user_station = (
        current_user.station
        if current_user.role == "STATION_OFFICER"
        else None
    )

    anomalies = []

    if SKLEARN_AVAILABLE and np is not None:
        # sklearn IsolationForest path
        X = []
        for f in firs:
            c_idx = crime_map.get(f.crime_type, len(ALL_CRIME_TYPES) - 1)
            X.append([c_idx, f.date_of_offence.hour, f.latitude, f.longitude, len(f.brief_facts or "")])

        X_arr = np.array(X, dtype=float)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_arr)

        iso = IsolationForest(contamination=0.08, random_state=42)
        predictions = iso.fit_predict(X_scaled)

        for idx, pred in enumerate(predictions):
            if pred != -1:
                continue
            fir = firs[idx]
            if user_district and fir.district != user_district:
                continue
            if user_station and fir.station != user_station:
                continue
            if current_user.role == "INVESTIGATOR" and fir.investigating_officer_id != current_user.officer_id:
                continue

            reason = _classify_anomaly_reason(fir)
            # IsolationForest flagged this as anomalous — give a fallback reason
            # even if no specific rule matched (prevents NoneType crash)
            if not reason:
                reason = "Statistical outlier: unusual combination of time, location and crime category."
            anomalies.append(_build_anomaly_entry(fir, reason))

    else:
        # Pure rule-based fallback when sklearn is missing
        for fir in firs:
            if user_district and fir.district != user_district:
                continue
            if user_station and fir.station != user_station:
                continue
            if current_user.role == "INVESTIGATOR" and fir.investigating_officer_id != current_user.officer_id:
                continue
            reason = _classify_anomaly_reason(fir)
            if reason:
                anomalies.append(_build_anomaly_entry(fir, reason))

    anomalies.sort(key=lambda x: x["severity_score"], reverse=True)
    return anomalies[:30]  # cap at 30


def _classify_anomaly_reason(fir) -> Optional[str]:
    """Rule-based anomaly classifier — returns reason string or None."""
    hour = fir.date_of_offence.hour if fir.date_of_offence else 12

    if fir.crime_type == "Cybercrime" and hour < 5:
        return "Atypical time-of-day: Cybercrime incident at 3–5 AM (normally daytime)."
    if fir.crime_type == "Burglary" and hour < 6:
        return "Atypical time-of-day: Burglary at 3–5 AM — unusually early for this station."
    if fir.crime_type == "Cattle Theft" and fir.district in ("Bengaluru Urban", "Mangaluru"):
        return "Atypical category: Cattle theft in dense urban district — unusual geographic context."
    if fir.crime_type == "Cybercrime" and fir.district in ("Belagavi", "Kalaburagi"):
        return "Atypical category: Cybercrime in rural district with no prior history."
    if fir.crime_type in ("Murder", "Robbery") and 9 <= hour <= 15:
        return "Atypical pattern: Violent crime during peak business hours (9 AM–3 PM)."
    if len(fir.brief_facts or "") > 450:
        return "Atypical complexity: Exceptionally detailed case description flagged for review."
    return None


def _build_anomaly_entry(fir, reason: str) -> Dict:
    return {
        "id":             fir.id,
        "fir_no":         fir.fir_no,
        "district":       fir.district,
        "station":        fir.station,
        "crime_type":     fir.crime_type,
        "date_reported":  fir.date_reported.strftime("%Y-%m-%d") if fir.date_reported else "N/A",
        "status":         fir.status,
        "anomaly_reason": reason,
        "severity_score": (
            85 if reason and ("Violent" in reason or "Murder" in reason)
            else 75 if reason and ("Cybercrime" in reason or "3 AM" in reason or "5 AM" in reason)
            else 60
        ),
    }
