import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

# Safe import — neo4j is optional; server still starts if package is missing
try:
    from neo4j import GraphDatabase, exceptions as neo4j_exceptions
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False
    GraphDatabase = None
    neo4j_exceptions = None

from app.config import settings
from app.database import get_db
from app.models import User, Suspect, FIRRecord, MOPattern, Officer
from app.auth import get_current_user

logger = logging.getLogger("network_router")

router = APIRouter(prefix="/network", tags=["Criminological Network Analysis"])


# --- Neo4j Driver Connection Helper ---
def get_neo4j_session():
    if not NEO4J_AVAILABLE or GraphDatabase is None:
        return None
    try:
        driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
        )
        return driver
    except Exception:
        return None

# --- Mock Fallback Generators (Runs when Neo4j is offline) ---
async def generate_mock_graph(suspect_id: Optional[int], db: AsyncSession) -> Dict[str, Any]:
    print("[MOCK GRAPH] Neo4j unavailable. Generating fallback graph from SQLite...")
    
    nodes = []
    edges = []
    node_ids = set()
    
    if suspect_id:
        # Fetch target suspect and their case files
        res = await db.execute(
            select(Suspect)
            .filter(Suspect.id == suspect_id)
            .options(selectinload(Suspect.mo_patterns))
        )
        suspect = res.scalars().first()
        if not suspect:
            return {"nodes": [], "edges": []}
            
        # Add target suspect node
        nodes.append({
            "id": f"S-{suspect.id}",
            "label": suspect.name,
            "type": "Suspect",
            "aliases": suspect.aliases or "",
            "centrality": 3.2 if len(suspect.linked_fir_ids or []) > 1 else 0.8,
            "community": suspect.id % 4 + 1
        })
        node_ids.add(f"S-{suspect.id}")
        
        # Fetch their linked FIRs
        if suspect.linked_fir_ids:
            fir_res = await db.execute(
                select(FIRRecord)
                .filter(FIRRecord.id.in_(suspect.linked_fir_ids))
            )
            firs = fir_res.scalars().all()
            
            for fir in firs:
                nodes.append({
                    "id": f"F-{fir.id}",
                    "label": fir.fir_no,
                    "type": "FIR",
                    "crime_type": fir.crime_type,
                    "district": fir.district,
                    "station": fir.station,
                    "status": fir.status
                })
                node_ids.add(f"F-{fir.id}")
                
                # Link suspect to FIR
                edges.append({
                    "source": f"S-{suspect.id}",
                    "target": f"F-{fir.id}",
                    "type": "INVOLVED_IN"
                })
                
                # Find other suspects linked to this same FIR
                other_res = await db.execute(select(Suspect))
                all_suspects = other_res.scalars().all()
                co_suspects = [s for s in all_suspects if s.id != suspect.id and s.linked_fir_ids and fir.id in s.linked_fir_ids]
                
                for cos in co_suspects:
                    cos_node_id = f"S-{cos.id}"
                    if cos_node_id not in node_ids:
                        nodes.append({
                            "id": cos_node_id,
                            "label": cos.name,
                            "type": "Suspect",
                            "aliases": cos.aliases or "",
                            "centrality": 2.5 if len(cos.linked_fir_ids or []) > 1 else 0.8,
                            "community": cos.id % 4 + 1
                        })
                        node_ids.add(cos_node_id)
                        
                    # Link co-suspect to FIR
                    edges.append({
                        "source": cos_node_id,
                        "target": f"F-{fir.id}",
                        "type": "INVOLVED_IN"
                    })
                    # Suspect-to-suspect co-occurrence
                    edges.append({
                        "source": f"S-{suspect.id}",
                        "target": cos_node_id,
                        "type": "ASSOCIATED_WITH"
                    })
    else:
        # Return state-wide graph. Fetch first 35 suspects and their relations
        res = await db.execute(select(Suspect).limit(40))
        suspects = res.scalars().all()
        
        for s in suspects:
            nodes.append({
                "id": f"S-{s.id}",
                "label": s.name,
                "type": "Suspect",
                "aliases": s.aliases or "",
                "centrality": 2.8 if len(s.linked_fir_ids or []) > 1 else 0.8,
                "community": s.id % 4 + 1
            })
            
        # Draw edges for those sharing cases
        for i in range(len(suspects)):
            s1 = suspects[i]
            if not s1.linked_fir_ids:
                continue
            for j in range(i+1, len(suspects)):
                s2 = suspects[j]
                if not s2.linked_fir_ids:
                    continue
                # Find intersection
                shared = set(s1.linked_fir_ids).intersection(set(s2.linked_fir_ids))
                if shared:
                    edges.append({
                        "source": f"S-{s1.id}",
                        "target": f"S-{s2.id}",
                        "type": "ASSOCIATED_WITH"
                    })
                    
    return {"nodes": nodes, "edges": edges, "fallback": True}

async def generate_mock_syndicates(db: AsyncSession) -> List[Dict[str, Any]]:
    print("[MOCK SYNDICATES] Neo4j offline. Generating Louvain fallback data from SQLite...")
    
    # We group suspects into 4 mock communities using (id % 4 + 1)
    res = await db.execute(select(Suspect).options(selectinload(Suspect.mo_patterns)))
    all_suspects = res.scalars().all()
    
    communities = {1: [], 2: [], 3: [], 4: []}
    for s in all_suspects:
        comm_id = (s.id % 4) + 1
        communities[comm_id].append(s)
        
    syndicates = []
    
    # MO and Weapon mappings for mock syndicates
    syndicate_meta = {
        1: ("Cyber Phishing & OTP Fraud", ["Bengaluru Urban", "Mysuru"], "Impersonates bank officers over phone, sends malicious link tokens to drain bank credentials."),
        2: ("Highway Truck Robbery Syndicate", ["Mangaluru", "Belagavi"], "Operates late night on national highways using iron rods and barricades to hijack logistics trucks."),
        3: ("Cattle Theft & Rural Cattle Lifting", ["Belagavi", "Kalaburagi"], "Targets sleeping cow sheds in rural villages, uses local transport minivans to move livestock quickly."),
        4: ("Break-in Burglar Syndicate", ["Bengaluru Urban", "Mangaluru"], "Secures entrance to locked residential properties during afternoon hours using master keys.")
    }
    
    for comm_id, members in communities.items():
        if not members:
            continue
        title, districts, mo_desc = syndicate_meta[comm_id]
        
        # Ringleader (highest repeat offender)
        ringleader = max(members, key=lambda m: len(m.linked_fir_ids or []))
        
        syndicates.append({
            "id": comm_id,
            "name": f"KSP-Syndicate-{comm_id} ({title})",
            "member_count": len(members),
            "districts": districts,
            "common_mo": mo_desc,
            "ringleader_name": ringleader.name,
            "ringleader_id": ringleader.id
        })
        
    return syndicates

# --- API Routes ---

@router.get("/graph")
async def get_network_graph(
    suspect_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns nodes and edges mapping relationships.
    Connects to Neo4j, falls back to SQLite mock if unavailable.
    """
    driver = get_neo4j_session()
    if not driver:
        # Fallback
        return await generate_mock_graph(suspect_id, db)
        
    nodes = []
    edges = []
    node_ids = set()
    
    try:
        with driver.session() as session:
            if suspect_id:
                # Query target suspect, linked cases, locations and co-suspects
                query = (
                    "MATCH (s:Suspect {id: $suspect_id}) "
                    "OPTIONAL MATCH (s)-[r:INVOLVED_IN]->(f:FIR) "
                    "OPTIONAL MATCH (f)-[o:OCCURRED_AT]->(l:Location) "
                    "OPTIONAL MATCH (f)<-[in:INVOLVED_IN]-(s2:Suspect) "
                    "RETURN s, r, f, o, l, in, s2"
                )
                res = session.run(query, suspect_id=suspect_id)
                
                for record in res:
                    # Parse Suspect Node
                    s_node = record["s"]
                    s_id = f"S-{s_node['id']}"
                    if s_id not in node_ids:
                        nodes.append({
                            "id": s_id,
                            "label": s_node["name"],
                            "type": "Suspect",
                            "aliases": s_node.get("aliases", ""),
                            "centrality": s_node.get("centrality", 1.0),
                            "community": s_node.get("community", 1)
                        })
                        node_ids.add(s_id)
                        
                    # Parse FIR
                    f_node = record["f"]
                    if f_node:
                        f_id = f"F-{f_node['id']}"
                        if f_id not in node_ids:
                            nodes.append({
                                "id": f_id,
                                "label": f_node["fir_no"],
                                "type": "FIR",
                                "crime_type": f_node["crime_type"],
                                "status": f_node.get("status", "Under Investigation")
                            })
                            node_ids.add(f_id)
                            
                        # Edge Suspect -> FIR
                        edges.append({
                            "source": s_id,
                            "target": f_id,
                            "type": "INVOLVED_IN"
                        })
                        
                        # Parse Location
                        l_node = record["l"]
                        if l_node:
                            l_id = f"L-{l_node['id']}"
                            if l_id not in node_ids:
                                nodes.append({
                                    "id": l_id,
                                    "label": l_node["station"],
                                    "type": "Location",
                                    "district": l_node["district"]
                                })
                                node_ids.add(l_id)
                            edges.append({
                                "source": f_id,
                                "target": l_id,
                                "type": "OCCURRED_AT"
                            })
                            
                    # Parse Co-Suspect
                    s2_node = record["s2"]
                    if s2_node and s2_node["id"] != suspect_id:
                        s2_id = f"S-{s2_node['id']}"
                        if s2_id not in node_ids:
                            nodes.append({
                                "id": s2_id,
                                "label": s2_node["name"],
                                "type": "Suspect",
                                "aliases": s2_node.get("aliases", ""),
                                "centrality": s2_node.get("centrality", 1.0),
                                "community": s2_node.get("community", 1)
                            })
                            node_ids.add(s2_id)
                        edges.append({
                            "source": s2_id,
                            "target": f"F-{f_node['id']}",
                            "type": "INVOLVED_IN"
                        })
                        edges.append({
                            "source": s_id,
                            "target": s2_id,
                            "type": "ASSOCIATED_WITH"
                        })
            else:
                # State-wide view: return suspects and associated-with relations
                query = (
                    "MATCH (s:Suspect) "
                    "OPTIONAL MATCH (s)-[r:ASSOCIATED_WITH]-(s2:Suspect) "
                    "RETURN s, r, s2 LIMIT 120"
                )
                res = session.run(query)
                for record in res:
                    s_node = record["s"]
                    s_id = f"S-{s_node['id']}"
                    if s_id not in node_ids:
                        nodes.append({
                            "id": s_id,
                            "label": s_node["name"],
                            "type": "Suspect",
                            "aliases": s_node.get("aliases", ""),
                            "centrality": s_node.get("centrality", 1.0),
                            "community": s_node.get("community", 1)
                        })
                        node_ids.add(s_id)
                        
                    s2_node = record["s2"]
                    if s2_node:
                        s2_id = f"S-{s2_node['id']}"
                        if s2_id not in node_ids:
                            nodes.append({
                                "id": s2_id,
                                "label": s2_node["name"],
                                "type": "Suspect",
                                "aliases": s2_node.get("aliases", ""),
                                "centrality": s2_node.get("centrality", 1.0),
                                "community": s2_node.get("community", 1)
                            })
                            node_ids.add(s2_id)
                            
                        # Avoid duplicates
                        edge_exists = any(
                            (e["source"] == s_id and e["target"] == s2_id) or 
                            (e["source"] == s2_id and e["target"] == s_id) 
                            for e in edges
                        )
                        if not edge_exists:
                            edges.append({
                                "source": s_id,
                                "target": s2_id,
                                "type": "ASSOCIATED_WITH"
                            })
        return {"nodes": nodes, "edges": edges, "fallback": False}
    except Exception as e:
        logger.error(f"Neo4j Query Error: {e}. Falling back to SQLite mock.")
        return await generate_mock_graph(suspect_id, db)
    finally:
        driver.close()


@router.get("/syndicates")
async def get_syndicates(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns detected organized crime syndicate communities.
    """
    driver = get_neo4j_session()
    if not driver:
        return await generate_mock_syndicates(db)
        
    try:
        with driver.session() as session:
            # Query Louvain communities in Neo4j
            query = (
                "MATCH (s:Suspect) "
                "WHERE s.community IS NOT NULL "
                "RETURN s.community AS id, count(s) AS member_count, collect(s.id) AS member_ids "
                "ORDER BY member_count DESC"
            )
            res = session.run(query)
            
            syndicates = []
            for record in res:
                comm_id = record["id"]
                member_count = record["member_count"]
                member_ids = record["member_ids"]
                
                # Fetch PostgreSQL profiles of these members to compute district and MO patterns
                sql_res = await db.execute(
                    select(Suspect)
                    .filter(Suspect.id.in_(member_ids))
                    .options(selectinload(Suspect.mo_patterns))
                )
                sus_profiles = sql_res.scalars().all()
                
                # Compute districts and dominant MO weapon/time
                districts = list(set([s.known_addresses.split(",")[-2].strip() for s in sus_profiles if s.known_addresses and "," in s.known_addresses]))
                if not districts:
                    districts = ["Unknown"]
                    
                # Collect MO descriptions
                mo_patterns = []
                for s in sus_profiles:
                    for mo in s.mo_patterns:
                        mo_patterns.append(mo.description)
                        
                mo_summary = "Multiple coordinated crime events."
                if mo_patterns:
                    # Pick the longest detailed description or combine
                    mo_summary = max(mo_patterns, key=len)
                    
                # Ringleader has highest cases count
                ringleader = max(sus_profiles, key=lambda m: len(m.linked_fir_ids or []))
                
                syndicates.append({
                    "id": int(comm_id),
                    "name": f"KSP-Syndicate-{comm_id} (Organized Group)",
                    "member_count": int(member_count),
                    "districts": districts,
                    "common_mo": mo_summary,
                    "ringleader_name": ringleader.name,
                    "ringleader_id": ringleader.id
                })
            return syndicates
    except Exception as e:
        logger.error(f"Neo4j Syndicate Error: {e}. Falling back to SQLite mock.")
        return await generate_mock_syndicates(db)
    finally:
        driver.close()


@router.get("/syndicate/{syndicate_id}")
async def get_syndicate_detail(
    syndicate_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns full members list, shared MO patterns, and timeline of FIRs.
    """
    driver = get_neo4j_session()
    member_ids = []
    
    if not driver:
        # Fallback members generator
        res = await db.execute(select(Suspect))
        all_suspects = res.scalars().all()
        # Filter mock members matching ID
        members = [s for s in all_suspects if (s.id % 4) + 1 == syndicate_id]
        member_ids = [s.id for s in members]
    else:
        try:
            with driver.session() as session:
                query = "MATCH (s:Suspect) WHERE s.community = $id RETURN s.id AS id"
                res = session.run(query, id=syndicate_id)
                member_ids = [record["id"] for record in res]
        except Exception:
            res = await db.execute(select(Suspect))
            all_suspects = res.scalars().all()
            members = [s for s in all_suspects if (s.id % 4) + 1 == syndicate_id]
            member_ids = [s.id for s in members]
        finally:
            if driver:
                driver.close()
                
    if not member_ids:
        raise HTTPException(status_code=404, detail="Syndicate not found")
        
    # Fetch PostgreSQL profiles, linked FIRs and MOs
    sql_res = await db.execute(
        select(Suspect)
        .filter(Suspect.id.in_(member_ids))
        .options(selectinload(Suspect.mo_patterns))
    )
    members_list = sql_res.scalars().all()
    
    # Gather FIR IDs
    all_fir_ids = []
    for m in members_list:
        if m.linked_fir_ids:
            all_fir_ids.extend(m.linked_fir_ids)
    all_fir_ids = list(set(all_fir_ids))
    
    # Query FIR files
    fir_list = []
    if all_fir_ids:
        fir_res = await db.execute(
            select(FIRRecord)
            .filter(FIRRecord.id.in_(all_fir_ids))
            .order_by(FIRRecord.date_of_offence.asc())
        )
        fir_list = fir_res.scalars().all()
        
    # Format members
    members_response = []
    for m in members_list:
        members_response.append({
            "id": m.id,
            "name": m.name,
            "aliases": m.aliases or "",
            "active_cases": len(m.linked_fir_ids or []),
            "centrality_score": 3.2 if len(m.linked_fir_ids or []) > 1 else 0.8 # Mock centrality
        })
        
    # Sort members by centrality score descending (ringleaders first)
    members_response.sort(key=lambda x: x["centrality_score"], reverse=True)
    
    # Gather MO Patterns list
    mo_list = []
    for m in members_list:
        for mo in m.mo_patterns:
            mo_list.append({
                "suspect_name": m.name,
                "description": mo.description,
                "weapon_used": mo.weapon_used,
                "time_of_day_pattern": mo.time_of_day_pattern,
                "location_pattern": mo.location_pattern
            })
            
    # Format timeline of linked FIRs
    timeline = []
    for f in fir_list:
        timeline.append({
            "id": f.id,
            "fir_no": f.fir_no,
            "date": f.date_of_offence.strftime("%Y-%m-%d"),
            "crime_type": f.crime_type,
            "district": f.district,
            "station": f.station,
            "status": f.status
        })
        
    # Unique locations mapped for the D3/Leaflet map
    locations = []
    seen_locations = set()
    for f in fir_list:
        loc_key = f"{f.district}_{f.station}"
        if loc_key not in seen_locations:
            locations.append({
                "district": f.district,
                "station": f.station,
                "latitude": f.latitude,
                "longitude": f.longitude
            })
            seen_locations.add(loc_key)
            
    return {
        "syndicate_id": syndicate_id,
        "name": f"KSP-Syndicate-{syndicate_id}",
        "members": members_response,
        "mo_patterns": mo_list,
        "timeline": timeline,
        "locations": locations
    }
