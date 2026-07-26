import asyncio
import httpx

async def verify_analytics():
    print("[VERIFY] Starting Phase 3 Geospatial & Analytical verification tests...")
    
    # Base URL for API
    base_url = "http://localhost:8000"
    
    # 1. Login as scrb_admin
    print("\n--- 1. Authenticating as scrb_admin ---")
    async with httpx.AsyncClient() as client:
        # Step 1: credentials
        login_res = await client.post(f"{base_url}/auth/login", json={
            "username": "scrb_admin",
            "password": "KspPassword123!"
        })
        assert login_res.status_code == 200, "Admin credentials login failed"
        pending_token = login_res.json()["pending_session_token"]
        
        # Step 2: send OTP
        send_res = await client.post(f"{base_url}/auth/otp/send", json={
            "pending_session_token": pending_token,
            "channel": "email"
        })
        assert send_res.status_code == 200, "OTP dispatch failed"
        
        # Since uvicorn runs the mock seeder, the verification OTP is captured on stdout.
        # But we can query the SQLite DB directly using SQLAlchemy, or we can use our test script.
        # Let's read the OTP from the SQLite DB.
        import os
        import sqlite3
        db_path = "./ksp_db.db"
        if not os.path.exists(db_path):
            # Try parent path
            db_path = "../ksp_db.db"
            
        # Standard sqlite3 read to bypass complex async code during test bootstrap
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT hashed_otp FROM otp_requests WHERE pending_session_token = ?", (pending_token,))
        row = cursor.fetchone()
        assert row is not None, "OTP request row not found in database"
        hashed_otp = row[0]
        
        # We need a plain text OTP to verify. Let's cheat by updating the DB hash to a known OTP: '999999'
        # We use bcrypt inside passlib. CryptContext:
        from passlib.context import CryptContext
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        test_otp = "999999"
        new_hash = pwd_context.hash(test_otp)
        
        cursor.execute("UPDATE otp_requests SET hashed_otp = ? WHERE pending_session_token = ?", (new_hash, pending_token))
        conn.commit()
        conn.close()
        
        # Step 3: verify OTP
        verify_res = await client.post(f"{base_url}/auth/otp/verify", json={
            "pending_session_token": pending_token,
            "otp": test_otp
        })
        assert verify_res.status_code == 200, "MFA verify failed"
        admin_token = verify_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_token}"}
        print("[VERIFY] Admin authentication successful. JWT retrieved.")

        # 2. Verify DBSCAN Hotspot Clustering
        print("\n--- 2. Requesting DBSCAN Hotspots ---")
        hotspots_res = await client.get(f"{base_url}/analytics/hotspots?district=Bengaluru+Urban&time_window_days=180", headers=headers)
        assert hotspots_res.status_code == 200, "Hotspots request failed"
        hotspots_data = hotspots_res.json()
        print(f"Status: {hotspots_res.status_code}")
        print(f"Total Hotspot Clusters Found: {len(hotspots_data.get('clusters', []))}")
        for cluster in hotspots_data.get("clusters", [])[:3]:
            print(f"  Cluster ID {cluster['cluster_id']}: Center Lat={cluster['center_latitude']:.4f}, Lng={cluster['center_longitude']:.4f} | Size={cluster['incident_count']} incidents | Crime={cluster['primary_crime_type']}")
        
        # 3. Verify Emerging Trend Alerts
        print("\n--- 3. Requesting Trend Alerts ---")
        trends_res = await client.get(f"{base_url}/analytics/trend-alerts", headers=headers)
        assert trends_res.status_code == 200, "Trend alerts request failed"
        trends_data = trends_res.json()
        print(f"Status: {trends_res.status_code}")
        print(f"Emerging Trends Flagged: {len(trends_data)}")
        for alert in trends_data:
            print(f"  [ALERT] District: {alert['district']} | Crime: {alert['crime_type']} | Growth: {alert['growth_factor']}x | Recent 30-Day Count: {alert['recent_count']} (Severity={alert['severity_score']}/10)")
            
        # Verify the seeded spikes are correctly flagged
        spiked_crimes = [a["crime_type"] for a in trends_data]
        spiked_districts = [a["district"] for a in trends_data]
        print(f"Spiked Categories: {spiked_crimes}")
        print(f"Spiked Districts: {spiked_districts}")
        assert "Cybercrime" in spiked_crimes or "Cattle Theft" in spiked_crimes, "Failed to capture the seeded crime spikes"

        # 4. Verify Case Detail Retrieval
        print("\n--- 4. Requesting FIR Detail (Authorized Admin) ---")
        # Fetch first FIR ID
        firs_res = await client.get(f"{base_url}/firs", headers=headers)
        firs_list = firs_res.json()
        assert len(firs_list) > 0, "No FIRs found in registry"
        sample_fir = firs_list[0]
        sample_id = sample_fir["id"]
        
        detail_res = await client.get(f"{base_url}/fir/{sample_id}", headers=headers)
        assert detail_res.status_code == 200, "FIR detail request failed"
        detail_data = detail_res.json()
        print(f"FIR Detail Retreived for: {detail_data['fir_no']}")
        print(f"  Crime Type: {detail_data['crime_type']}")
        print(f"  Officer: {detail_data['investigating_officer']['name'] if detail_data.get('investigating_officer') else 'None'}")
        print(f"  Victims registered: {len(detail_data.get('victims', []))}")
        assert detail_data["fir_no"] == sample_fir["fir_no"]

        # 5. Verify RBAC / Jurisdictional Bounds Protection (Investigator Scope)
        print("\n--- 5. Verifying Row-Level Security Scoping (Investigator) ---")
        # Log in as investigator
        login_res = await client.post(f"{base_url}/auth/login", json={
            "username": "investigator",
            "password": "KspPassword123!"
        })
        pending_token = login_res.json()["pending_session_token"]
        
        # Override OTP in database for login
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("UPDATE otp_requests SET hashed_otp = ? WHERE pending_session_token = ?", (new_hash, pending_token))
        conn.commit()
        conn.close()
        
        verify_res = await client.post(f"{base_url}/auth/otp/verify", json={
            "pending_session_token": pending_token,
            "otp": test_otp
        })
        investigator_token = verify_res.json()["access_token"]
        inv_headers = {"Authorization": f"Bearer {investigator_token}"}
        
        # Investigator queries case list. Check that they only see their district's cases
        inv_firs_res = await client.get(f"{base_url}/firs", headers=inv_headers)
        inv_firs = inv_firs_res.json()
        
        districts_seen = set([f["district"] for f in inv_firs])
        print(f"Investigator case search returned {len(inv_firs)} cases.")
        print(f"Districts seen by investigator: {districts_seen}")
        assert districts_seen == {"Bengaluru Urban"}, "Investigator was served cases outside their assigned district!"

        # Let's find an FIR ID belonging to Mysuru (outside Investigator's scope)
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, fir_no FROM fir_records WHERE district = 'Mysuru' LIMIT 1")
        mysuru_row = cursor.fetchone()
        conn.close()
        
        if mysuru_row:
            mysuru_id, mysuru_fir_no = mysuru_row
            print(f"Attempting to read Mysuru case file: {mysuru_fir_no} (ID={mysuru_id}) as Bengaluru Investigator...")
            blocked_res = await client.get(f"{base_url}/fir/{mysuru_id}", headers=inv_headers)
            print(f"Response Status: {blocked_res.status_code} - Detail: {blocked_res.json()}")
            assert blocked_res.status_code == 403, "Failed to block cross-jurisdiction access!"
            print("[VERIFY] Row-level security restriction successfully enforced (403 Forbidden).")

        # 6. Verify that the violation was logged in Audit Logs
        print("\n--- 6. Verifying Audit Log Governance Trail ---")
        audit_res = await client.get(f"{base_url}/audit/logs", headers=headers)
        audit_list = audit_res.json()
        recent_logs = [l for l in audit_list if l["action"] == "ACCESS_RECORD"]
        print(f"Retrieved {len(recent_logs)} access audit logs.")
        
        # Verify the top log is the failure attempt we just simulated
        failed_access_log = next((l for l in recent_logs if l["status"] == "FAILURE"), None)
        assert failed_access_log is not None, "Failed access event was not captured in the audit logs table!"
        print(f"Captured audit log: [{failed_access_log['timestamp']}] User: {failed_access_log['username']} | Resource: {failed_access_log['resource_accessed']} (ID={failed_access_log['resource_id']}) | Action: {failed_access_log['action_type']} | Status: {failed_access_log['status']}")

    print("\n[SUCCESS] Phase 3 verification tests passed successfully!")

if __name__ == "__main__":
    asyncio.run(verify_analytics())
