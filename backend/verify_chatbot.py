import asyncio
import httpx
import os
import sqlite3

async def verify_chatbot():
    print("[VERIFY] Starting Phase 7 Chatbot integration verification tests...")
    
    base_url = "http://localhost:8000"
    
    # Bypass OTP challenge helpers
    db_path = "./ksp_db.db"
    if not os.path.exists(db_path):
        db_path = "../ksp_db.db"
        
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    test_otp = "999999"
    new_hash = pwd_context.hash(test_otp)
    
    # Login as admin
    print("\n--- 1. Authenticating as scrb_admin ---")
    async with httpx.AsyncClient() as client:
        login_res = await client.post(f"{base_url}/auth/login", json={
            "username": "scrb_admin",
            "password": "KspPassword123!"
        })
        assert login_res.status_code == 200, "Admin credentials login failed"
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
        assert verify_res.status_code == 200, "MFA verify failed"
        admin_token = verify_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_token}"}
        print("[VERIFY] Admin authenticated.")

        # 2. Test chatbot query by badge number (Ramesh = 4021)
        print("\n--- 2. Querying Chatbot: 'what is Officer badge 4021 working on' ---")
        chat_res = await client.post(
            f"{base_url}/chatbot/query", 
            json={"query": "what is Officer badge 4021 working on"}, 
            headers=headers
        )
        assert chat_res.status_code == 200, "Chatbot query failed"
        chat_data = chat_res.json()
        print(f"Status: {chat_res.status_code}")
        print(f"Summary: {chat_data['summary']}")
        print(f"Matched Officer: {chat_data['officer_name']} (Badge: {chat_data['badge_no']})")
        print(f"Structured Cases Returned: {len(chat_data['cases'])}")
        
        assert chat_data["badge_no"] == "4021"
        assert len(chat_data["cases"]) > 0, "Officer 4021 should have active caseload"
        for case in chat_data["cases"]:
            print(f"  - Case: {case['fir_no']} | Crime: {case['crime_type']} | Status: {case['status']}")
            assert "fir_no" in case
            assert "status" in case

        # 3. Test chatbot query by name and type solved
        print("\n--- 3. Querying Chatbot: 'cases solved by Ramesh' ---")
        chat_res2 = await client.post(
            f"{base_url}/chatbot/query", 
            json={"query": "cases solved by Ramesh"}, 
            headers=headers
        )
        assert chat_res2.status_code == 200, "Chatbot name query failed"
        chat_data2 = chat_res2.json()
        print(f"Status: {chat_res2.status_code}")
        print(f"Summary: {chat_data2['summary']}")
        print(f"Matched Officer: {chat_data2['officer_name']}")
        print(f"Solved Cases Returned: {len(chat_data2['cases'])}")
        
        assert "Ramesh" in chat_data2["officer_name"]
        for case in chat_data2["cases"]:
            assert case["status"] in ["Solved", "Chargesheet Filed", "Closed"]

    print("\n[SUCCESS] Chatbot intent parsing and SQLite data mapping integration tests passed!")

if __name__ == "__main__":
    asyncio.run(verify_chatbot())
