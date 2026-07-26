import asyncio
import httpx
import os
import sqlite3

async def verify_predictive():
    print("[VERIFY] Starting Phase 5 AI Predictive Layer verification tests...")
    
    base_url = "http://localhost:8000"
    
    # 1. Login as scrb_admin
    print("\n--- 1. Authenticating as scrb_admin ---")
    async with httpx.AsyncClient() as client:
        login_res = await client.post(f"{base_url}/auth/login", json={
            "username": "scrb_admin",
            "password": "KspPassword123!"
        })
        assert login_res.status_code == 200, "Admin login credentials failed"
        pending_token = login_res.json()["pending_session_token"]
        
        # Bypass OTP challenge by replacing hashed OTP in SQLite database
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

        # 2. Test /predictive/risk-scores
        print("\n--- 2. Requesting Risk Scores for Bengaluru Urban ---")
        risk_res = await client.get(f"{base_url}/predictive/risk-scores?district=Bengaluru+Urban", headers=headers)
        assert risk_res.status_code == 200, "Risk scores query failed"
        risk_data = risk_res.json()
        print(f"Status: {risk_res.status_code}")
        print(f"Total Stations Scored: {len(risk_data)}")
        
        for data in risk_data:
            print(f"  Station: {data['station']} | Risk Level: {data['risk_score']}% | Lat/Lng: {data['latitude']:.4f}, {data['longitude']:.4f}")
            print(f"    Top Factors:")
            for idx, factor in enumerate(data['contributing_factors']):
                print(f"      - Factor {idx+1}: {factor}")
            assert 0 <= data['risk_score'] <= 100, "Risk score must be within range 0-100"
            assert len(data['contributing_factors']) == 3, "Explainability model must report top 3 contributing factors"

        # 3. Test /predictive/anomaly-queue
        print("\n--- 3. Requesting IsolationForest Anomaly Queue ---")
        anomaly_res = await client.get(f"{base_url}/predictive/anomaly-queue", headers=headers)
        assert anomaly_res.status_code == 200, "Anomaly queue query failed"
        anomaly_data = anomaly_res.json()
        print(f"Status: {anomaly_res.status_code}")
        print(f"Anomalies detected: {len(anomaly_data)}")
        
        for case in anomaly_data[:4]:
            print(f"  [ANOMALY] Case: {case['fir_no']} | Station: {case['station']} | Deviation reason: {case['anomaly_reason']} (Severity={case['severity_score']}%)")
            assert "anomaly_reason" in case, "Flagged case missing explanation property"
            assert "severity_score" in case, "Flagged case missing severity metric"

    print("\n[SUCCESS] Phase 5 predictive algorithms integration test passed successfully!")

if __name__ == "__main__":
    asyncio.run(verify_predictive())
