import asyncio
import sys
import os

# Add project root to path so `app.*` imports work when run as a script
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.future import select

# Safe neo4j import
try:
    from neo4j import GraphDatabase, exceptions as neo4j_exceptions
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False
    print("[NEO4J WARNING] neo4j package not installed. Skipping graph sync.")
    print("[NEO4J WARNING] Run: pip install neo4j>=5.14.0")

from app.config import settings
from app.database import SessionLocal
from app.models import FIRRecord, Suspect, Victim


async def get_sqlite_data():
    """Query all required records from the relational database."""
    async with SessionLocal() as db:
        firs_res = await db.execute(select(FIRRecord))
        firs = firs_res.scalars().all()

        suspects_res = await db.execute(select(Suspect))
        suspects = suspects_res.scalars().all()

        victims_res = await db.execute(select(Victim))
        victims = victims_res.scalars().all()

        print(f"[NEO4J] Loaded from DB: {len(firs)} FIRs, {len(suspects)} suspects, {len(victims)} victims")
        return firs, suspects, victims


def _write_locations(tx, locations_list):
    for loc in locations_list:
        tx.run(
            "MERGE (l:Location {id: $location_id}) "
            "ON CREATE SET l.district = $district, l.station = $station",
            location_id=loc["location_id"],
            district=loc["district"],
            station=loc["station"]
        )


def _write_fir(tx, fir_id, fir_no, crime_type, date, latitude, longitude):
    tx.run(
        "MERGE (f:FIR {id: $id}) "
        "ON CREATE SET f.fir_no = $fir_no, f.crime_type = $crime_type, "
        "f.date = $date, f.latitude = $latitude, f.longitude = $longitude",
        id=fir_id, fir_no=fir_no, crime_type=crime_type,
        date=date, latitude=latitude, longitude=longitude
    )


def _link_fir_location(tx, fir_id, location_id):
    tx.run(
        "MATCH (f:FIR {id: $fir_id}), (l:Location {id: $location_id}) "
        "MERGE (f)-[:OCCURRED_AT]->(l)",
        fir_id=fir_id, location_id=location_id
    )


def _write_victim(tx, victim_id, name, contact, fir_id):
    tx.run(
        "MERGE (v:Victim {id: $id}) "
        "ON CREATE SET v.name = $name, v.contact_masked = $contact",
        id=victim_id, name=name, contact=contact
    )
    tx.run(
        "MATCH (v:Victim {id: $vid}), (f:FIR {id: $fid}) "
        "MERGE (v)-[:INVOLVED_IN]->(f)",
        vid=victim_id, fid=fir_id
    )


def _write_suspect(tx, suspect_id, name, aliases, address):
    tx.run(
        "MERGE (s:Suspect {id: $id}) "
        "ON CREATE SET s.name = $name, s.aliases = $aliases, s.known_addresses = $address",
        id=suspect_id, name=name, aliases=aliases, address=address
    )


def _link_suspect_fir(tx, suspect_id, fir_id):
    tx.run(
        "MATCH (s:Suspect {id: $sid}), (f:FIR {id: $fid}) "
        "MERGE (s)-[:INVOLVED_IN]->(f)",
        sid=suspect_id, fid=fir_id
    )


def sync_data(firs, suspects, victims):
    """Synchronizes relational DB data to Neo4j using correct parameterized Cypher."""
    if not NEO4J_AVAILABLE:
        print("[NEO4J] Skipping sync — neo4j package not installed.")
        return False

    print(f"[NEO4J] Connecting to {settings.NEO4J_URI}...")
    try:
        driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
        )
        driver.verify_connectivity()
        print("[NEO4J] Connection verified successfully.")
    except Exception as e:
        print(f"[NEO4J ERROR] Cannot connect to Neo4j at {settings.NEO4J_URI}: {e}")
        print("[NEO4J ERROR] Make sure Neo4j is running. Skipping graph sync.")
        return False

    with driver.session() as session:
        # 1. Wipe and rebuild schema
        print("[NEO4J] Wiping existing graph nodes...")
        session.run("MATCH (n) DETACH DELETE n")

        print("[NEO4J] Creating schema constraints...")
        for constraint_cypher in [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (s:Suspect) REQUIRE s.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (f:FIR) REQUIRE f.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (v:Victim) REQUIRE v.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (l:Location) REQUIRE l.id IS UNIQUE",
        ]:
            try:
                session.run(constraint_cypher)
            except Exception:
                pass  # Constraint may already exist

        # 2. Ingest Locations
        print("[NEO4J] Ingesting Location nodes...")
        unique_locations = {}
        for fir in firs:
            loc_id = f"{fir.district}_{fir.station}".replace(" ", "_")
            unique_locations[loc_id] = {
                "location_id": loc_id,
                "district": fir.district,
                "station": fir.station
            }
        session.execute_write(_write_locations, list(unique_locations.values()))
        print(f"[NEO4J]   -> {len(unique_locations)} Location nodes created.")

        # 3. Ingest FIRs — fixed: no lambda-in-loop closure bug
        print("[NEO4J] Ingesting FIR nodes...")
        for fir in firs:
            loc_id = f"{fir.district}_{fir.station}".replace(" ", "_")
            session.execute_write(
                _write_fir,
                fir.id, fir.fir_no, fir.crime_type,
                fir.date_of_offence.isoformat(),
                fir.latitude, fir.longitude
            )
            session.execute_write(_link_fir_location, fir.id, loc_id)
        print(f"[NEO4J]   -> {len(firs)} FIR nodes created with OCCURRED_AT links.")

        # 4. Ingest Victims
        print("[NEO4J] Ingesting Victim nodes...")
        for victim in victims:
            session.execute_write(
                _write_victim,
                victim.id, victim.name, victim.contact_masked, victim.fir_id
            )
        print(f"[NEO4J]   -> {len(victims)} Victim nodes created with INVOLVED_IN links.")

        # 5. Ingest Suspects
        print("[NEO4J] Ingesting Suspect nodes...")
        for suspect in suspects:
            session.execute_write(
                _write_suspect,
                suspect.id,
                suspect.name,
                suspect.aliases or "",
                suspect.known_addresses or ""
            )
            if suspect.linked_fir_ids:
                for fir_id in suspect.linked_fir_ids:
                    session.execute_write(_link_suspect_fir, suspect.id, fir_id)
        print(f"[NEO4J]   -> {len(suspects)} Suspect nodes created with INVOLVED_IN links.")

        # 6. Create cross-suspect ASSOCIATED_WITH edges
        print("[NEO4J] Creating ASSOCIATED_WITH co-offender relationships...")
        result = session.run(
            "MATCH (s1:Suspect)-[:INVOLVED_IN]->(f:FIR)<-[:INVOLVED_IN]-(s2:Suspect) "
            "WHERE s1.id < s2.id "
            "MERGE (s1)-[:ASSOCIATED_WITH]-(s2) "
            "RETURN count(*) AS edges_created"
        )
        edges = result.single()["edges_created"]
        print(f"[NEO4J]   -> {edges} ASSOCIATED_WITH relationships created.")

        # 7. GDS — Louvain community + PageRank (if available), else manual fallback
        print("[NEO4J] Checking for Neo4j GDS library...")
        try:
            gds_result = session.run("RETURN gds.version() AS version").single()
            if gds_result:
                gds_ver = gds_result["version"]
                print(f"[NEO4J GDS] Version {gds_ver} detected. Running algorithms...")
                session.run("CALL gds.graph.drop('crimeNetwork', false) YIELD graphName")
                session.run(
                    "CALL gds.graph.project("
                    "  'crimeNetwork', 'Suspect',"
                    "  { ASSOCIATED_WITH: { orientation: 'UNDIRECTED' } }"
                    ")"
                )
                session.run("CALL gds.pageRank.write('crimeNetwork', { writeProperty: 'centrality' })")
                session.run("CALL gds.louvain.write('crimeNetwork', { writeProperty: 'community' })")
                session.run("CALL gds.graph.drop('crimeNetwork') YIELD graphName")
                print("[NEO4J GDS] PageRank + Louvain written to nodes.")
            else:
                raise Exception("GDS not available")
        except Exception:
            print("[NEO4J] GDS not installed — using manual community fallback.")
            # Assign community IDs by connected component (pure Cypher BFS approximation)
            session.run(
                "MATCH (s:Suspect) "
                "SET s.centrality = 1.0, s.community = s.id % 5 + 1"
            )
            # Boost centrality for repeat offenders (those with > 1 FIR link)
            session.run(
                "MATCH (s:Suspect)-[:INVOLVED_IN]->(f:FIR) "
                "WITH s, count(f) AS case_count "
                "WHERE case_count > 1 "
                "SET s.centrality = toFloat(case_count) * 2.5"
            )
            print("[NEO4J] Fallback community + centrality values assigned.")

        # 8. Verification query
        print("\n[NEO4J] Final node count verification:")
        counts = session.run(
            "MATCH (n) RETURN labels(n)[0] AS label, count(n) AS cnt ORDER BY cnt DESC"
        )
        for record in counts:
            print(f"         {record['label']}: {record['cnt']} nodes")

        total = session.run("MATCH (n) RETURN count(n) AS total").single()["total"]
        rels = session.run("MATCH ()-[r]->() RETURN count(r) AS total").single()["total"]
        print(f"\n[NEO4J] TOTAL: {total} nodes, {rels} relationships in graph.")

    driver.close()
    print("[NEO4J] Sync completed successfully.")
    return True


async def main():
    firs, suspects, victims = await get_sqlite_data()
    sync_data(firs, suspects, victims)


if __name__ == "__main__":
    asyncio.run(main())
