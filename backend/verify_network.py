import asyncio
import httpx
import os
import sqlite3

async def verify_network():
    print("[VERIFY] Starting Phase 4 Criminological Network Analysis verification tests...")
    
    base_url = "http://localhost:8000"
    
    # 1. Login as scrb_admin to get headers
    print("\n--- 1. Authenticating as scrb_admin ---")
    async with httpx.AsyncClient() as client:
        login_res = await client.post(f"{base_url}/auth/login", json={
            "username": "scrb_admin",
            "password": "KspPassword123!"
        })
        assert login_res.status_code == 200, "Admin credentials login failed"
        pending_token = login_res.json()["pending_session_token"]
        
        # Override OTP in database for testing
        db_path = "./ksp_db.db"
        if not os.path.exists(db_path):
            db_path = "../ksp_db.db"
            
        from passlib.context import CryptContext
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        test_otp = "999999"
        new_hash = pwd_context.hash(test_otp)
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("UPDATE otp_requests SET hashed_otp = ? WHERE pending_session_token = ?", (new_hash, pending_token))
        conn.commit()
        conn.close()
        
        verify_res = await client.post(f"{base_url}/auth/otp/verify", json={
            "pending_session_token": pending_token,
            "otp": test_otp
        })
        assert verify_res.status_code == 200, "MFA verify failed"
        admin_token = verify_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_token}"}
        print("[VERIFY] Admin authenticated.")

        # 2. Verify network/graph state-wide view
        print("\n--- 2. Requesting State-wide Graph Topology ---")
        graph_res = await client.get(f"{base_url}/network/graph", headers=headers)
        assert graph_res.status_code == 200, "Graph query failed"
        graph_data = graph_res.json()
        print(f"Status: {graph_res.status_code}")
        print(f"Nodes Returned: {len(graph_data.get('nodes', []))}")
        print(f"Edges/Links Returned: {len(graph_data.get('edges', []))}")
        print(f"Graph Fallback mode: {graph_data.get('fallback', False)}")
        
        assert len(graph_data.get('nodes', [])) > 0, "No nodes returned in graph"
        suspect_nodes = [n for n in graph_data['nodes'] if n['type'] == 'Suspect']
        print(f"  Suspect nodes found: {len(suspect_nodes)}")
        assert len(suspect_nodes) > 0, "No suspect nodes found in topology"

        # 3. Verify network/graph scoped by suspect_id
        print("\n--- 3. Requesting Graph Scoped by Suspect ID=5 ---")
        scoped_res = await client.get(f"{base_url}/network/graph?suspect_id=5", headers=headers)
        assert scoped_res.status_code == 200, "Scoped graph query failed"
        scoped_data = scoped_res.json()
        print(f"Status: {scoped_res.status_code}")
        print(f"Nodes in target scope: {len(scoped_data.get('nodes', []))}")
        print(f"Edges in target scope: {len(scoped_data.get('edges', []))}")
        
        # Verify target node is in response
        target_found = any(n['id'] == 'S-5' for n in scoped_data['nodes'])
        assert target_found, "Target suspect node S-5 missing from scoped output!"
        print("[VERIFY] Target suspect node S-5 confirmed in scoped topology.")

        # 4. Verify Organized Crime Syndicates (Louvain communities)
        print("\n--- 4. Requesting Syndicate Communities ---")
        syndicates_res = await client.get(f"{base_url}/network/syndicates", headers=headers)
        assert syndicates_res.status_code == 200, "Syndicates request failed"
        syndicates_data = syndicates_res.json()
        print(f"Status: {syndicates_res.status_code}")
        print(f"Total Syndicate Groups Detected: {len(syndicates_data)}")
        for syn in syndicates_data[:4]:
            print(f"  [Syndicate {syn['id']}] Name: {syn['name']} | Members: {syn['member_count']} | Ringleader: {syn['ringleader_name']} (ID={syn['ringleader_id']})")
        assert len(syndicates_data) > 0, "No syndicate communities returned"

        # 5. Verify Syndicate details
        sample_syn_id = syndicates_data[0]["id"]
        print(f"\n--- 5. Requesting Syndicate Details for ID={sample_syn_id} ---")
        detail_res = await client.get(f"{base_url}/network/syndicate/{sample_syn_id}", headers=headers)
        assert detail_res.status_code == 200, "Syndicate detail request failed"
        detail_data = detail_res.json()
        print(f"Status: {detail_res.status_code}")
        print(f"Syndicate Name: {detail_data['name']}")
        print(f"Timeline Offenses: {len(detail_data.get('timeline', []))}")
        print(f"Geographic Stations footprint: {len(detail_data.get('locations', []))}")
        
        # Check members sorting centrality
        centralities = [m["centrality_score"] for m in detail_data["members"]]
        print(f"Members PageRank Centralities: {centralities}")
        # Ensure sorted descending
        assert centralities == sorted(centralities, reverse=True), "Members are not sorted descending by PageRank centrality!"
        print("[VERIFY] Members list successfully sorted descending by centrality (ringleaders prioritized).")

    print("\n[SUCCESS] Phase 4 network analysis integration test suite passed!")

if __name__ == "__main__":
    asyncio.run(verify_network())
