"""
KSP Crime Intelligence Platform — Rich Demo Seed Data
======================================================
Generates a compelling, judge-ready dataset with named officers, realistic
FIR clusters, and 12 repeat offenders forming visible network syndicates.

Run from the backend/ directory:
    python -m app.seed          (via module)
    python run_seed_and_sync.py  (via master runner)
"""
import asyncio
import random
import datetime
from sqlalchemy.future import select

from app.database import engine, Base, SessionLocal
from app.config import settings
from app.models import (
    User, OTPRequest, AuditLog,
    Officer, FIRRecord, Suspect, Victim, MOPattern
)
from app.auth import hash_password

# ── Named Officers (15 total, 5 districts) ─────────────────────────────────
NAMED_OFFICERS = [
    # Bengaluru Urban
    {"name": "Insp. Ramesh Gowda",    "badge": "KSP-4021", "rank": "Inspector",   "district": "Bengaluru Urban", "station": "Whitefield PS",   "role": "DISTRICT_OFFICER", "solved": 47, "active": 6},
    {"name": "Insp. Ananya Reddy",    "badge": "KSP-3312", "rank": "Inspector",   "district": "Bengaluru Urban", "station": "Koramangala PS",  "role": "DISTRICT_OFFICER", "solved": 38, "active": 4},
    {"name": "SI Vikram Naidu",       "badge": "KSP-4455", "rank": "Sub-Inspector","district": "Bengaluru Urban", "station": "Indiranagar PS",  "role": "INVESTIGATOR",    "solved": 25, "active": 5},
    # Mysuru
    {"name": "SI Manjunath K",        "badge": "KSP-5109", "rank": "Sub-Inspector","district": "Mysuru",          "station": "Vijayanagar PS",  "role": "INVESTIGATOR",    "solved": 29, "active": 5},
    {"name": "Insp. Kavitha Urs",     "badge": "KSP-5201", "rank": "Inspector",   "district": "Mysuru",          "station": "Devaraja PS",     "role": "DISTRICT_OFFICER", "solved": 31, "active": 3},
    {"name": "HC Sunil Babu",         "badge": "KSP-5388", "rank": "Head Constable","district": "Mysuru",         "station": "Lashkar PS",      "role": "INVESTIGATOR",    "solved": 18, "active": 4},
    # Mangaluru
    {"name": "Insp. Deepa Shetty",    "badge": "KSP-2287", "rank": "Inspector",   "district": "Mangaluru",       "station": "Kadri PS",        "role": "DISTRICT_OFFICER", "solved": 33, "active": 3},
    {"name": "SI Harish Alva",        "badge": "KSP-2341", "rank": "Sub-Inspector","district": "Mangaluru",       "station": "Urwa PS",         "role": "INVESTIGATOR",    "solved": 21, "active": 4},
    {"name": "HC Rashmi D'Souza",     "badge": "KSP-2490", "rank": "Head Constable","district": "Mangaluru",      "station": "Pandeshwar PS",   "role": "INVESTIGATOR",    "solved": 14, "active": 3},
    # Belagavi
    {"name": "SI Praveen Kumar",      "badge": "KSP-6034", "rank": "Sub-Inspector","district": "Belagavi",        "station": "Camp PS",         "role": "INVESTIGATOR",    "solved": 22, "active": 4},
    {"name": "Insp. Shobha Patil",    "badge": "KSP-6112", "rank": "Inspector",   "district": "Belagavi",        "station": "Khade Bazar PS",  "role": "DISTRICT_OFFICER", "solved": 28, "active": 3},
    {"name": "HC Basavaraj M",        "badge": "KSP-6250", "rank": "Head Constable","district": "Belagavi",       "station": "Market PS",       "role": "INVESTIGATOR",    "solved": 16, "active": 5},
    # Kalaburagi
    {"name": "Insp. Mallikarjun R",   "badge": "KSP-7003", "rank": "Inspector",   "district": "Kalaburagi",      "station": "Chowk PS",        "role": "DISTRICT_OFFICER", "solved": 35, "active": 4},
    {"name": "SI Geeta Biradar",      "badge": "KSP-7145", "rank": "Sub-Inspector","district": "Kalaburagi",      "station": "Station Bazar PS","role": "INVESTIGATOR",    "solved": 19, "active": 6},
    {"name": "HC Srinivas Rathod",    "badge": "KSP-7290", "rank": "Head Constable","district": "Kalaburagi",     "station": "Raghavendra Nagar PS","role": "INVESTIGATOR", "solved": 12, "active": 3},
]

# ── Station coordinates (for geographic clustering) ─────────────────────────
STATION_COORDS = {
    # Bengaluru Urban — tight cluster for DBSCAN
    "Whitefield PS":   (12.9698, 77.7499),
    "Koramangala PS":  (12.9352, 77.6245),
    "Indiranagar PS":  (12.9716, 77.6409),
    # Mysuru — near railway station cluster
    "Vijayanagar PS":  (12.3214, 76.6102),
    "Devaraja PS":     (12.3120, 76.6498),
    "Lashkar PS":      (12.3162, 76.6588),
    # Mangaluru
    "Kadri PS":        (12.8942, 74.8621),
    "Urwa PS":         (12.9001, 74.8354),
    "Pandeshwar PS":   (12.8592, 74.8432),
    # Belagavi
    "Camp PS":         (15.8610, 74.5011),
    "Khade Bazar PS":  (15.8521, 74.5085),
    "Market PS":       (15.8582, 74.5162),
    # Kalaburagi
    "Chowk PS":        (17.3421, 76.8315),
    "Station Bazar PS":(17.3250, 76.8421),
    "Raghavendra Nagar PS": (17.3182, 76.8290),
}

STATION_DISTRICT = {s: o["district"] for o in NAMED_OFFICERS for s in [o["station"]]}

IPC_SECTIONS = {
    "Chain Snatching":  "Section 379-A IPC, Section 392 IPC",
    "Vehicle Theft":    "Section 379 IPC",
    "Cybercrime":       "Section 66 IT Act, Section 420 IPC",
    "Cattle Theft":     "Section 379 IPC, Sec 11 Cattle Prevention Act",
    "Murder":           "Section 302 IPC",
    "Assault":          "Section 323, Section 324 IPC",
    "Robbery":          "Section 392, Section 397 IPC",
    "Burglary":         "Section 457, Section 380 IPC",
    "Theft":            "Section 379 IPC",
}

CRIME_TYPES = list(IPC_SECTIONS.keys())

# ── 12 Named Repeat Offenders (network story for judges) ───────────────────
REPEAT_OFFENDERS = [
    {
        "name": "Suresh Naik",
        "alias": "Chain Suresh",
        "address": "14, 4th Cross, Koramangala, Bengaluru Urban, Karnataka",
        "crime_type": "Chain Snatching",
        "stations": ["Koramangala PS", "Indiranagar PS", "Whitefield PS"],
        "mo": "Targets women on two-wheelers at signal stops during evening rush hours. Uses a stolen Hero Splendor bike. Always operates with a pillion rider as lookout. Identified by a distinctive red helmet.",
        "weapon": "None",
        "time_pattern": "Evening (4 PM - 8 PM)",
        "location_pattern": "Signal junctions and congested roads",
        "fir_count": 5,
    },
    {
        "name": "Iqbal Pasha",
        "alias": "Iqbal Mechanic",
        "address": "22, Industrial Layout, Mysuru, Karnataka",
        "crime_type": "Vehicle Theft",
        "stations": ["Vijayanagar PS", "Devaraja PS"],
        "mo": "Specializes in stealing high-end motorcycles from railway station parking lots. Uses duplicate keys sourced from a counterfeit key ring. Operates between 10 PM and 2 AM.",
        "weapon": "None",
        "time_pattern": "Late Night (12 AM - 4 AM)",
        "location_pattern": "Railway station parking lots",
        "fir_count": 4,
    },
    {
        "name": "Ravi Kumar",
        "alias": "Ravi Spare",
        "address": "7, Bannur Road, Mysuru, Karnataka",
        "crime_type": "Vehicle Theft",
        "stations": ["Vijayanagar PS", "Devaraja PS", "Lashkar PS"],
        "mo": "Co-accused with Iqbal Pasha in vehicle theft ring. Responsible for transporting stolen vehicles to chop shops. Uses a modified Tempo Traveller. Known to file false police complaints to create alibi.",
        "weapon": "None",
        "time_pattern": "Late Night (12 AM - 4 AM)",
        "location_pattern": "Railway station parking lots",
        "fir_count": 4,
    },
    {
        "name": "Murugan Swamy",
        "alias": "Cyber Murugan",
        "address": "Apartment 3B, Kodigehalli, Bengaluru Urban, Karnataka",
        "crime_type": "Cybercrime",
        "stations": ["Whitefield PS", "Koramangala PS"],
        "mo": "Operates OTP phishing schemes targeting bank customers. Calls victims posing as KYC officers of nationalized banks. Arrested twice but granted bail.",
        "weapon": "None",
        "time_pattern": "Daytime (8 AM - 4 PM)",
        "location_pattern": "Remote — phone-based attacks",
        "fir_count": 3,
    },
    {
        "name": "Bharat Lamani",
        "alias": "Cattle Bharat",
        "address": "Village Shirhatti, Belagavi District, Karnataka",
        "crime_type": "Cattle Theft",
        "stations": ["Camp PS", "Khade Bazar PS", "Market PS"],
        "mo": "Leads a gang of 4-5 individuals who steal cattle from rural farms during pre-dawn hours. Uses a covered truck to transport stolen animals across district lines. Sells through illegal abattoirs.",
        "weapon": "Sickle",
        "time_pattern": "Early Morning (4 AM - 8 AM)",
        "location_pattern": "Rural farmlands",
        "fir_count": 4,
    },
    {
        "name": "Shivappa Nayak",
        "alias": "Shiva Dada",
        "address": "Near Bus Stand, Kalaburagi, Karnataka",
        "crime_type": "Robbery",
        "stations": ["Chowk PS", "Station Bazar PS"],
        "mo": "Armed robbery of petty traders and street vendors. Operates in groups of 3. Targets closing-time cash collections from shops. Uses iron rods to threaten victims.",
        "weapon": "Iron Rod",
        "time_pattern": "Night (8 PM - 12 AM)",
        "location_pattern": "Commercial shops",
        "fir_count": 3,
    },
    {
        "name": "Nazeer Ahmed",
        "alias": "Nazeer Cash",
        "address": "Old Town, Kalaburagi, Karnataka",
        "crime_type": "Robbery",
        "stations": ["Chowk PS", "Raghavendra Nagar PS"],
        "mo": "Co-accused with Shivappa Nayak. Acts as driver and getaway vehicle operator. Uses stolen autos for escape. Has history of evading arrest by crossing into Telangana.",
        "weapon": "Knife",
        "time_pattern": "Night (8 PM - 12 AM)",
        "location_pattern": "Commercial shops",
        "fir_count": 3,
    },
    {
        "name": "Laxman Gowda",
        "alias": "Laxman Hatchet",
        "address": "Rural Layout, Mangaluru South, Karnataka",
        "crime_type": "Burglary",
        "stations": ["Kadri PS", "Urwa PS"],
        "mo": "Targets residential bungalows in coastal Mangaluru during festival seasons when owners are away. Scouts locations days in advance. Enters through rear windows. Leaves no fingerprints — wears surgical gloves.",
        "weapon": "None",
        "time_pattern": "Late Night (12 AM - 4 AM)",
        "location_pattern": "Residential properties",
        "fir_count": 3,
    },
    {
        "name": "Prakash Bhat",
        "alias": "Prakash ATM",
        "address": "Bejai, Mangaluru, Karnataka",
        "crime_type": "Theft",
        "stations": ["Pandeshwar PS", "Kadri PS"],
        "mo": "Specializes in ATM vestibule theft. Installs card skimmers on ATM machines at night, returns next day to collect data. Works with a network to clone cards.",
        "weapon": "None",
        "time_pattern": "Late Night (12 AM - 4 AM)",
        "location_pattern": "Bank ATMs",
        "fir_count": 3,
    },
    {
        "name": "Arun Sharma",
        "alias": "Arun Pocket",
        "address": "Gandhi Nagar, Mysuru, Karnataka",
        "crime_type": "Theft",
        "stations": ["Lashkar PS", "Vijayanagar PS"],
        "mo": "Pickpocket specialist operating in crowded tourist areas near Mysuru Palace. Works in teams of 2, one to distract and one to steal. Targets phone and wallet combinations.",
        "weapon": "None",
        "time_pattern": "Daytime (8 AM - 4 PM)",
        "location_pattern": "Public parks",
        "fir_count": 3,
    },
    {
        "name": "Venkatesh Reddy",
        "alias": "Venky Don",
        "address": "Whitefield Main Road, Bengaluru Urban, Karnataka",
        "crime_type": "Assault",
        "stations": ["Whitefield PS", "Indiranagar PS"],
        "mo": "Hired muscle for land dispute extortion. Assaults victims with wooden clubs. Has connections to local real-estate mafias. Repeat offender with 3 prior charge-sheets.",
        "weapon": "Wooden Club",
        "time_pattern": "Evening (4 PM - 8 PM)",
        "location_pattern": "Isolated lanes",
        "fir_count": 3,
    },
    {
        "name": "Dawood Mirza",
        "alias": "Dawood Wire",
        "address": "Near Old Fort, Belagavi, Karnataka",
        "crime_type": "Cybercrime",
        "stations": ["Camp PS", "Market PS"],
        "mo": "Runs fake job portal scams targeting unemployed youth. Collects advance payment for fake placements. Uses multiple SIM cards and burner phones. Known to operate from rented rooms under false names.",
        "weapon": "None",
        "time_pattern": "Daytime (8 AM - 4 PM)",
        "location_pattern": "Remote — phone-based attacks",
        "fir_count": 3,
    },
]


def mask_contact(phone: str) -> str:
    digits = ''.join(filter(str.isdigit, phone))
    if len(digits) >= 6:
        return f"+91-{digits[:3]}***{digits[-2:]}"
    return "+91-98765XXXXX"


async def clear_database(db):
    print("[SEED] Wiping existing database tables...")
    if settings.DATABASE_URL.startswith("sqlite"):
        try:
            await db.execute(Base.metadata.tables["fir_records"].update().values(victim_id=None))
            await db.commit()
        except Exception:
            pass
    for table in reversed(Base.metadata.sorted_tables):
        try:
            await db.execute(table.delete())
        except Exception:
            pass
    await db.commit()
    print("[SEED] Database cleared.")


async def seed_data(clear: bool = True):
    async with SessionLocal() as db:
        if clear:
            await clear_database(db)


        # ── 1. Officers ──────────────────────────────────────────────────
        print("[SEED] Inserting 15 named officers...")
        officers_by_station = {}
        officers_by_district = {}

        for od in NAMED_OFFICERS:
            join_year = random.randint(2010, 2020)
            join_date = datetime.date(join_year, random.randint(1, 12), random.randint(1, 28))
            off = Officer(
                name=od["name"],
                badge_no=od["badge"],
                rank=od["rank"],
                district=od["district"],
                station=od["station"],
                role=od["role"],
                cases_solved=od["solved"],
                cases_active=od["active"],
                join_date=join_date,
            )
            db.add(off)

        await db.commit()

        result = await db.execute(select(Officer))
        all_officers = result.scalars().all()

        for off in all_officers:
            officers_by_station.setdefault(off.station, []).append(off)
            officers_by_district.setdefault(off.district, []).append(off)

        print(f"[SEED]   ✓ {len(all_officers)} officers inserted.")

        # ── 2. FIR Records (300 total) ───────────────────────────────────
        print("[SEED] Generating 300 FIR records with geographic clustering...")
        now = datetime.datetime.utcnow()
        fir_list = []
        fir_counter = 1000

        # Helper
        def make_fir(station, crime_type, days_ago, status, lat_noise=0.003, lng_noise=0.003):
            nonlocal fir_counter
            base_lat, base_lng = STATION_COORDS[station]
            lat = base_lat + random.gauss(0, lat_noise)
            lng = base_lng + random.gauss(0, lng_noise)
            offence_dt = now - datetime.timedelta(days=days_ago,
                                                   hours=random.randint(0, 23),
                                                   minutes=random.randint(0, 59))
            district = STATION_DISTRICT[station]
            officers_pool = officers_by_station.get(station) or officers_by_district.get(district, all_officers)
            officer = random.choice(officers_pool)

            if status in ("Solved", "Chargesheet Filed"):
                accused_status = random.choices(
                    ["In Judicial Custody", "On Bail", "Convicted", "Acquitted"],
                    weights=[30, 40, 20, 10], k=1)[0]
                if accused_status == "Convicted":
                    years = random.randint(1, 7)
                    fine = random.randint(5, 50)
                    punishment = f"{years} year{'s' if years>1 else ''} rigorous imprisonment under {IPC_SECTIONS[crime_type].split(',')[0]}. Fine of ₹{fine},000."
                elif accused_status == "Acquitted":
                    punishment = "Acquitted — insufficient evidence presented before the court."
                else:
                    punishment = None
            else:
                accused_status = "Absconding"
                punishment = None

            hour = offence_dt.hour
            time_label = (
                "Late Night (12 AM - 4 AM)" if 0 <= hour < 4
                else "Early Morning (4 AM - 8 AM)" if hour < 8
                else "Daytime (8 AM - 4 PM)" if hour < 16
                else "Evening (4 PM - 8 PM)" if hour < 20
                else "Night (8 PM - 12 AM)"
            )

            fir_no = f"FIR-{fir_counter}/{offence_dt.year}"
            fir_counter += 1

            return FIRRecord(
                fir_no=fir_no,
                district=district,
                station=station,
                crime_type=crime_type,
                ipc_sections=IPC_SECTIONS[crime_type],
                date_of_offence=offence_dt,
                date_reported=offence_dt + datetime.timedelta(hours=random.randint(2, 72)),
                latitude=lat,
                longitude=lng,
                status=status,
                brief_facts=(
                    f"Complainant reported that on {offence_dt.strftime('%d-%m-%Y')}, during "
                    f"{time_label.lower()}, the accused committed {crime_type.lower()} near "
                    f"{station.replace(' PS', '')} locality. Investigations are under progress."
                ),
                punishment_awarded=punishment,
                accused_current_status=accused_status,
                investigating_officer_id=officer.id,
            )

        def pick_status(solved_bias=False):
            if solved_bias:
                return random.choices(
                    ["Solved", "Chargesheet Filed", "Under Investigation", "Closed"],
                    weights=[35, 25, 30, 10], k=1)[0]
            return random.choices(
                ["Solved", "Chargesheet Filed", "Under Investigation", "Closed"],
                weights=[30, 25, 35, 10], k=1)[0]

        # A) 18 chain-snatching FIRs in Koramangala/Indiranagar — last 45 days (TREND SPIKE)
        print("[SEED]   → Seeding chain-snatching cluster (Bengaluru Urban, last 45 days)...")
        for _ in range(9):
            fir_list.append(make_fir("Koramangala PS", "Chain Snatching",
                                     random.randint(1, 45), pick_status(), 0.004, 0.004))
        for _ in range(9):
            fir_list.append(make_fir("Indiranagar PS", "Chain Snatching",
                                     random.randint(1, 45), pick_status(), 0.004, 0.004))

        # B) 12 vehicle-theft FIRs near Mysuru railway station (geographically tight)
        print("[SEED]   → Seeding vehicle-theft cluster (Mysuru, last 6 months)...")
        for _ in range(6):
            fir_list.append(make_fir("Vijayanagar PS", "Vehicle Theft",
                                     random.randint(30, 180), pick_status(), 0.002, 0.002))
        for _ in range(6):
            fir_list.append(make_fir("Devaraja PS", "Vehicle Theft",
                                     random.randint(30, 180), pick_status(), 0.002, 0.002))

        # C) Anomaly-flaggable FIRs (unusual hour/crime combo for IsolationForest)
        print("[SEED]   → Seeding anomaly-flaggable FIRs (unusual time/location combos)...")
        # Burglary at 3AM when 95% are 10PM-midnight
        for _ in range(3):
            fir = make_fir("Kadri PS", "Burglary", random.randint(5, 60), "Under Investigation")
            # Force hour to 3 AM
            fir.date_of_offence = fir.date_of_offence.replace(hour=3, minute=random.randint(0, 30))
            fir_list.append(fir)
        # Cybercrime in a station that has never had it (Cattle-heavy Belagavi rural)
        for _ in range(2):
            fir_list.append(make_fir("Khade Bazar PS", "Cybercrime",
                                     random.randint(10, 30), "Under Investigation"))

        # D) Remaining 255 FIRs — distributed across all stations, last 18 months
        all_stations = list(STATION_COORDS.keys())
        base_crimes = ["Theft", "Assault", "Cybercrime", "Robbery", "Cattle Theft", "Murder", "Burglary", "Vehicle Theft"]
        base_weights = [28, 18, 15, 10, 8, 4, 10, 7]

        while len(fir_list) < 300:
            station = random.choice(all_stations)
            crime = random.choices(base_crimes, weights=base_weights, k=1)[0]

            # Extra spike bias in last 45 days
            days_ago = random.randint(1, 540)
            if days_ago <= 45:
                district = STATION_DISTRICT[station]
                if district == "Bengaluru Urban" and random.random() < 0.4:
                    crime = "Chain Snatching"
                elif district == "Belagavi" and random.random() < 0.45:
                    crime = "Cattle Theft"
                elif district == "Mysuru" and random.random() < 0.35:
                    crime = "Vehicle Theft"

            fir_list.append(make_fir(station, crime, days_ago, pick_status(solved_bias=True)))

        db.add_all(fir_list)
        await db.commit()

        result = await db.execute(select(FIRRecord))
        all_firs = result.scalars().all()
        fir_id_list = [f.id for f in all_firs]
        fir_by_id = {f.id: f for f in all_firs}

        print(f"[SEED]   ✓ {len(all_firs)} FIR records inserted.")

        # ── 3. Victims (1 per FIR) ──────────────────────────────────────
        print("[SEED] Generating victims...")
        victim_list = []
        first_names = ["Priya", "Suma", "Ravi", "Arun", "Kavitha", "Suresh", "Lakshmi",
                        "Mohammed", "Deepa", "Rajesh", "Meena", "Vikas", "Anitha", "Ganesh"]
        last_names = ["Sharma", "Gowda", "Reddy", "Naik", "Rao", "Hegde", "Patil",
                       "Kumar", "Shetty", "Nair", "Bhat", "Joshi", "Yadav", "Desai"]

        for fir in all_firs:
            name = f"{random.choice(first_names)} {random.choice(last_names)}"
            digits = str(random.randint(6000000000, 9999999999))
            masked = f"+91-{digits[:3]}***{digits[-2:]}"
            victim_list.append(Victim(name=name, contact_masked=masked, fir_id=fir.id))

        db.add_all(victim_list)
        await db.commit()

        result = await db.execute(select(Victim))
        all_victims = result.scalars().all()
        victim_by_fir = {v.fir_id: v.id for v in all_victims}

        for fir in all_firs:
            fir.victim_id = victim_by_fir.get(fir.id)
        await db.commit()
        print(f"[SEED]   ✓ {len(all_victims)} victims inserted.")

        # ── 4. Suspects — 12 repeat offenders + 68 single-case ──────────
        print("[SEED] Generating 80 suspects (12 named repeat offenders + 68 single-case)...")

        # Build index: station → FIR ids
        firs_by_station = {}
        for fir in all_firs:
            firs_by_station.setdefault(fir.station, []).append(fir.id)

        # Build index: crime_type → FIR ids
        firs_by_crime = {}
        for fir in all_firs:
            firs_by_crime.setdefault(fir.crime_type, []).append(fir.id)

        for ro in REPEAT_OFFENDERS:
            # Pick FIRs matching this offender's crime type from their stations
            candidate_ids = []
            for st in ro["stations"]:
                for fid in firs_by_station.get(st, []):
                    if fir_by_id[fid].crime_type == ro["crime_type"]:
                        candidate_ids.append(fid)

            # Fallback: any FIR of that crime type
            if len(candidate_ids) < ro["fir_count"]:
                candidate_ids += firs_by_crime.get(ro["crime_type"], [])

            candidate_ids = list(set(candidate_ids))
            linked_ids = random.sample(candidate_ids, min(ro["fir_count"], len(candidate_ids)))
            if not linked_ids:
                linked_ids = random.sample(fir_id_list, ro["fir_count"])

            suspect = Suspect(
                name=ro["name"],
                aliases=ro["alias"],
                known_addresses=ro["address"],
                linked_fir_ids=linked_ids,
            )
            db.add(suspect)
            await db.flush()

            mo = MOPattern(
                suspect_id=suspect.id,
                description=ro["mo"],
                weapon_used=ro["weapon"],
                time_of_day_pattern=ro["time_pattern"],
                location_pattern=ro["location_pattern"],
            )
            db.add(mo)

        await db.commit()

        # 68 single-case suspects
        single_first = ["Shyam", "Manoj", "Abdul", "Kiran", "Santosh", "Vivek",
                         "Imran", "Sanjay", "Rohit", "Pavan", "Dilip", "Sridhar",
                         "Nagaraj", "Ashok", "Girish", "Naveen", "Ramakrishna", "Chandrashekar"]
        single_last  = ["Gowda", "Reddy", "Khan", "Nayak", "Rao", "Joshi", "Patil",
                         "Sharma", "Hegde", "Verma", "Shetty", "Bhat", "Desai", "Kumar"]
        weapon_opts  = ["None", "Knife", "Iron Rod", "Wooden Club", "Sickle"]
        time_opts    = ["Late Night (12 AM - 4 AM)", "Daytime (8 AM - 4 PM)",
                         "Evening (4 PM - 8 PM)", "Night (8 PM - 12 AM)"]
        loc_opts     = ["Isolated lanes", "Residential properties",
                         "Commercial shops", "Bank ATMs", "Public parks", "Rural farmlands"]

        for _ in range(68):
            name = f"{random.choice(single_first)} {random.choice(single_last)}"
            linked = [random.choice(fir_id_list)]
            wep = random.choice(weapon_opts)
            tim = random.choice(time_opts)
            loc = random.choice(loc_opts)

            suspect = Suspect(
                name=name,
                aliases=None,
                known_addresses=f"Unknown address, Karnataka",
                linked_fir_ids=linked,
            )
            db.add(suspect)
            await db.flush()

            mo = MOPattern(
                suspect_id=suspect.id,
                description=f"Suspect commits crimes targeting {loc.lower()} using {wep.lower()}.",
                weapon_used=wep,
                time_of_day_pattern=tim,
                location_pattern=loc,
            )
            db.add(mo)

        await db.commit()
        result = await db.execute(select(Suspect))
        all_suspects = result.scalars().all()
        print(f"[SEED]   ✓ {len(all_suspects)} suspects inserted.")

        # ── 5. User accounts ─────────────────────────────────────────────
        print("[SEED] Creating 4 user accounts...")
        blr_do = next((o for o in all_officers if o.district == "Bengaluru Urban" and o.role == "DISTRICT_OFFICER"), None)
        blr_inv = next((o for o in all_officers if o.district == "Bengaluru Urban" and o.role == "INVESTIGATOR"), None)
        blr_so = next((o for o in all_officers if o.station == "Koramangala PS"), None)

        users = [
            User(username="scrb_admin",       hashed_password=hash_password("KspPassword123!"),
                 email="admin@ksp.gov.in",     phone="+91-9900000001",
                 role="SCRB_ADMIN",            district=None, station=None, officer_id=None),
            User(username="district_officer",  hashed_password=hash_password("KspPassword123!"),
                 email="district@ksp.gov.in",  phone="+91-9900000002",
                 role="DISTRICT_OFFICER",      district="Bengaluru Urban",
                 station=blr_do.station if blr_do else "Koramangala PS",
                 officer_id=blr_do.id if blr_do else None),
            User(username="investigator",      hashed_password=hash_password("KspPassword123!"),
                 email="investigator@ksp.gov.in", phone="+91-9900000003",
                 role="INVESTIGATOR",          district="Bengaluru Urban",
                 station=blr_inv.station if blr_inv else "Indiranagar PS",
                 officer_id=blr_inv.id if blr_inv else None),
            User(username="station_officer",   hashed_password=hash_password("KspPassword123!"),
                 email="station@ksp.gov.in",   phone="+91-9900000004",
                 role="STATION_OFFICER",       district="Bengaluru Urban",
                 station="Koramangala PS",
                 officer_id=blr_so.id if blr_so else None),
        ]
        db.add_all(users)
        await db.commit()
        print("[SEED]   ✓ 4 user accounts created (scrb_admin, district_officer, investigator, station_officer).")

        # ── 6. Audit logs ────────────────────────────────────────────────
        print("[SEED] Generating 60 audit log entries...")
        actions = ["LOGIN_ATTEMPT", "OTP_SENT", "OTP_VERIFIED", "ACCESS_RECORD"]
        resources = ["fir_records", "suspects", "officers", "audit_logs"]
        usernames = ["scrb_admin", "district_officer", "investigator", "station_officer"]

        audit_logs = []
        for j in range(60):
            action = random.choice(actions)
            res_accessed = random.choice(resources) if "ACCESS" in action or random.random() < 0.5 else None
            act_type = "READ" if res_accessed else "AUTH"
            log_time = now - datetime.timedelta(days=random.randint(0, 180), hours=random.randint(0, 23))
            audit_logs.append(AuditLog(
                timestamp=log_time,
                username=random.choice(usernames),
                action=action,
                channel="email" if action == "OTP_SENT" else None,
                status="SUCCESS" if random.random() < 0.88 else "FAILURE",
                ip_address=f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}",
                user_agent="Mozilla/5.0 (Windows NT 10.0) KSP-Agent/2.0",
                details=f"Accessed {res_accessed}" if res_accessed else "Authentication event",
                action_type=act_type,
                resource_accessed=res_accessed,
                resource_id=str(random.randint(1, 300)) if res_accessed else None,
            ))
        db.add_all(audit_logs)
        await db.commit()
        print("[SEED]   ✓ 60 audit logs inserted.")
        print("\n[SEED] ✅ All tables seeded successfully!")


if __name__ == "__main__":
    asyncio.run(seed_data())
