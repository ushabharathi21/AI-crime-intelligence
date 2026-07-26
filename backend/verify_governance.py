import asyncio
import httpx
import os
import sqlite3

async def verify_governance():
    print("[VERIFY] Starting Phase 6 Case-Outcome & Governance verification tests...")
    
    base_url = "http://localhost:8000"
    
    # Bypass OTP challenge helpers
    db_path = "./ksp_db.db"
    if not os.path.exists(db_path):
        db_path = "../ksp_db.db"
        
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    test_otp = "999999"
    new_hash = pwd_context.hash(test_otp)
    
    async def get_token_for(username):
        async with httpx.AsyncClient() as client:
            login_res = await client.post(f"{base_url}/auth/login", json={
                "username": username,
                "password": "KspPassword123!"
            })
            pending_token = login_res.json()["pending_session_token"]
            
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("UPDATE otp_requests SET hashed_otp = ? WHERE pending_session_token = ?", (new_hash, pending_token))
            conn.commit()
            conn.close()
            
            verify_res = await client.post(f"{base_url}/auth/otp/verify", json={
                "pending_session_token": pending_token,
                "otp": test_otp
            })
            return verify_res.json()["access_token"]

    # 1. Authenticate Auditor
    print("\n--- 1. Authenticating as auditor ---")
    auditor_token = await get_token_for("auditor")
    aud_headers = {"Authorization": f"Bearer {auditor_token}"}
    print("[VERIFY] Auditor authenticated.")

    # 2. Authenticate Investigator
    print("--- 2. Authenticating as investigator ---")
    investigator_token = await get_token_for("investigator")
    inv_headers = {"Authorization": f"Bearer {investigator_token}"}
    print("[VERIFY] Investigator authenticated.")

    async with httpx.AsyncClient() as client:
        # 3. Verify /audit/logs Access (Restricted to Auditor/Admin)
        print("\n--- 3. Testing RBAC restrictions on /audit/logs ---")
        
        # Auditor should succeed
        aud_res = await client.get(f"{base_url}/audit/logs", headers=aud_headers)
        print(f"Auditor request: Status={aud_res.status_code}")
        assert aud_res.status_code == 200, "Auditor should be allowed to read audit logs"
        logs = aud_res.json()
        print(f"Retrieved {len(logs)} audit registry lines.")
        assert len(logs) > 0, "Audit logs list should not be empty"
        print(f"  Sample log: [{logs[0]['timestamp']}] User: {logs[0]['username']} | Action: {logs[0]['action']}")
        
        # Investigator should fail with 403
        inv_res = await client.get(f"{base_url}/audit/logs", headers=inv_headers)
        print(f"Investigator request: Status={inv_res.status_code} | Msg={inv_res.json()}")
        assert inv_res.status_code == 403, "Investigator must be blocked from reading audit logs"
        print("[VERIFY] RBAC checks correctly blocking investigator from audit registers.")

        # 4. Verify /dashboard/summary
        print("\n--- 4. Requesting dashboard summaries ---")
        summary_res = await client.get(f"{base_url}/dashboard/summary", headers=aud_headers)
        assert summary_res.status_code == 200, "Dashboard summary failed"
        summary_data = summary_res.json()
        print(f"Status: {summary_res.status_code}")
        print(f"Total Cases: {summary_data['total_cases']}")
        print(f"Solved: {summary_data['solved_cases']} | Unsolved: {summary_data['unsolved_cases']}")
        print("District Caseload breakdowns:")
        for dist, counts in list(summary_data["district_breakdown"].items())[:3]:
            print(f"  {dist}: Solved={counts['solved']}, Unsolved={counts['unsolved']}")
        
        assert summary_data["total_cases"] == summary_data["solved_cases"] + summary_data["unsolved_cases"]

        # 5. Verify /officers list directory
        print("\n--- 5. Requesting Officers Directory ---")
        off_res = await client.get(f"{base_url}/officers", headers=aud_headers)
        assert off_res.status_code == 200, "Officers listing failed"
        officers_list = off_res.json()
        print(f"Status: {off_res.status_code}")
        print(f"Officers in directory: {len(officers_list)}")
        sample_off = officers_list[0]
        print(f"  Sample: {sample_off['name']} | Rank: {sample_off['rank']} | Badge: {sample_off['badge_no']} | Active cases: {sample_off['active_cases']}")
        assert len(officers_list) > 0, "Officers list should not be empty"

        # 6. Verify /officers/{officer_id} profiles and criticality scores
        sample_off_id = sample_off["id"]
        print(f"\n--- 6. Requesting Officer Profile Details for ID={sample_off_id} ---")
        profile_res = await client.get(f"{base_url}/officers/{sample_off_id}", headers=aud_headers)
        assert profile_res.status_code == 200, "Officer profile query failed"
        profile_data = profile_res.json()
        print(f"Status: {profile_res.status_code}")
        print(f"Officer Name: {profile_data['officer']['name']} | Station: {profile_data['officer']['station']}")
        print(f"Active Caseload count: {len(profile_data['active_cases'])}")
        print(f"Resolved history count: {len(profile_data['resolved_cases'])}")
        
        metrics = profile_data["criticality_metrics"]
        print("Criticality scorecard breakdown:")
        print(f"  Final score: {metrics['criticality_score']}%")
        print(f"  Organized Crime Cases Handled: {metrics['organized_crime_cases']}")
        print(f"  Average case complexity score: {metrics['average_complexity']}/10")
        print(f"  Resolution success rate: {metrics['resolution_rate']}%")
        
        assert 10 <= metrics["criticality_score"] <= 98, "Criticality score bounds violated"

    print("\n[SUCCESS] Phase 6 case outcome & governance integration checks passed successfully!")

if __name__ == "__main__":
    asyncio.run(verify_governance())
