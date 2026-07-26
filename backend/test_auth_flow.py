import asyncio
import sys
import os
from httpx import AsyncClient
from sqlalchemy.future import select

# Add parent path to import app correctly
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.main import app
from app.database import engine, Base, SessionLocal
from app.models import User, OTPRequest
from app.auth import hash_password, pwd_context

async def test_flow():
    print("[TEST] Starting integration tests for KSP Auth Flow...")
    
    # 1. Initialize DB tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    
    # 2. Seed test users
    async with SessionLocal() as db:
        test_user = User(
            username="officer_test",
            hashed_password=hash_password("KspPassword123!"),
            email="test_officer@ksp.gov.in",
            phone="+91-9900000005",
            role="INVESTIGATOR",
            district="Bengaluru City",
            station="Cubbon Park PS"
        )
        auditor_user = User(
            username="auditor_test",
            hashed_password=hash_password("KspPassword123!"),
            email="test_auditor@ksp.gov.in",
            phone="+91-9900000006",
            role="AUDITOR",
            district=None,
            station=None
        )
        db.add_all([test_user, auditor_user])
        await db.commit()
    
    print("[TEST] Database initialized and seeded.")

    # We use httpx.AsyncClient to query the FastAPI app directly without spinning up a server
    async with AsyncClient(app=app, base_url="http://test") as ac:
        
        # Test 1: Invalid Login
        print("\n--- Test 1: Invalid Credentials ---")
        login_res = await ac.post("/auth/login", json={
            "username": "officer_test",
            "password": "WrongPassword!"
        })
        print(f"Status: {login_res.status_code}")
        print(f"Detail: {login_res.json()}")
        assert login_res.status_code == 401
        
        # Test 2: Valid Login (Step 1)
        print("\n--- Test 2: Valid Login (Credentials) ---")
        login_res = await ac.post("/auth/login", json={
            "username": "officer_test",
            "password": "KspPassword123!"
        })
        print(f"Status: {login_res.status_code}")
        data = login_res.json()
        print(f"Data: {data}")
        assert login_res.status_code == 200
        assert "pending_session_token" in data
        assert data["masked_email"] == "t***@ksp.gov.in"
        assert data["masked_phone"] == "+91-99000XXXXX"
        
        pending_token = data["pending_session_token"]
        
        # Test 3: Send OTP (Step 2)
        print("\n--- Test 3: Send OTP ---")
        send_res = await ac.post("/auth/otp/send", json={
            "pending_session_token": pending_token,
            "channel": "email"
        })
        print(f"Status: {send_res.status_code}")
        print(f"Response: {send_res.json()}")
        assert send_res.status_code == 200
        
        # Retrieve the OTP from DB to verify it
        async with SessionLocal() as db:
            result = await db.execute(
                select(OTPRequest).filter(OTPRequest.pending_session_token == pending_token)
            )
            otp_req = result.scalars().first()
            assert otp_req is not None
            print(f"[TEST Helper] Captured pending OTP Request (attempts={otp_req.attempts})")
            
        # Test 4: OTP Lockout (Step 3 - Failures)
        print("\n--- Test 4: Verify Failures and Lockout ---")
        # Try wrong OTP 3 times
        for i in range(1, 4):
            verify_res = await ac.post("/auth/otp/verify", json={
                "pending_session_token": pending_token,
                "otp": "000000"
            })
            print(f"Attempt {i} Status: {verify_res.status_code} - Detail: {verify_res.json()}")
            if i < 3:
                assert verify_res.status_code == 400
            else:
                assert verify_res.status_code == 403
                
        # Test 5: Verify correct OTP flow (requires re-login)
        print("\n--- Test 5: Restart Flow and Verify Correct OTP ---")
        login_res = await ac.post("/auth/login", json={
            "username": "officer_test",
            "password": "KspPassword123!"
        })
        pending_token = login_res.json()["pending_session_token"]
        
        await ac.post("/auth/otp/send", json={
            "pending_session_token": pending_token,
            "channel": "email"
        })
        
        # Override the OTP hash in DB to '123456' for predictable testing
        async with SessionLocal() as db:
            result = await db.execute(
                select(OTPRequest).filter(OTPRequest.pending_session_token == pending_token)
            )
            otp_req = result.scalars().first()
            otp_req.hashed_otp = pwd_context.hash("123456")
            await db.commit()
            
        # Verify correct OTP
        verify_res = await ac.post("/auth/otp/verify", json={
            "pending_session_token": pending_token,
            "otp": "123456"
        })
        print(f"Verify Status: {verify_res.status_code}")
        tokens = verify_res.json()
        print(f"Tokens: {tokens}")
        assert verify_res.status_code == 200
        assert "access_token" in tokens
        
        access_token = tokens["access_token"]
        cookies = verify_res.cookies
        print(f"Cookies returned: {dict(cookies)}")
        assert "refresh_token" in cookies
        
        # Test 6: Access current user using Access Token
        print("\n--- Test 6: Access /auth/me ---")
        me_res = await ac.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
        print(f"Status: {me_res.status_code}")
        user_data = me_res.json()
        print(f"User: {user_data}")
        assert me_res.status_code == 200
        assert user_data["username"] == "officer_test"
        assert user_data["role"] == "INVESTIGATOR"
        assert user_data["district"] == "Bengaluru City"
        assert user_data["station"] == "Cubbon Park PS"
        
        # Test 7: Verify RBAC restriction (INVESTIGATOR cannot access /audit/logs)
        print("\n--- Test 7: Verify RBAC Restriction (Failed Access) ---")
        audit_res = await ac.get("/audit/logs", headers={"Authorization": f"Bearer {access_token}"})
        print(f"Status: {audit_res.status_code}")
        print(f"Detail: {audit_res.json()}")
        assert audit_res.status_code == 403
        
        # Test 8: Login as Auditor to verify successful RBAC check
        print("\n--- Test 8: Login as Auditor and Retrieve Audit Logs ---")
        login_res = await ac.post("/auth/login", json={
            "username": "auditor_test",
            "password": "KspPassword123!"
        })
        pending_token = login_res.json()["pending_session_token"]
        
        await ac.post("/auth/otp/send", json={
            "pending_session_token": pending_token,
            "channel": "phone"
        })
        
        async with SessionLocal() as db:
            result = await db.execute(
                select(OTPRequest).filter(OTPRequest.pending_session_token == pending_token)
            )
            otp_req = result.scalars().first()
            otp_req.hashed_otp = pwd_context.hash("654321")
            await db.commit()
            
        verify_res = await ac.post("/auth/otp/verify", json={
            "pending_session_token": pending_token,
            "otp": "654321"
        })
        
        auditor_token = verify_res.json()["access_token"]
        
        # Retrieve Audit Logs
        audit_res = await ac.get("/audit/logs", headers={"Authorization": f"Bearer {auditor_token}"})
        print(f"Status: {audit_res.status_code}")
        logs_list = audit_res.json()
        print(f"Retrieved {len(logs_list)} audit log entries.")
        assert audit_res.status_code == 200
        assert len(logs_list) > 0
        
        for log in logs_list[:5]:
            print(f"  [{log['timestamp']}] User: {log['username']} | Action: {log['action']} | Status: {log['status']}")

    print("\n[SUCCESS] Integration test suite passed successfully!")

if __name__ == "__main__":
    asyncio.run(test_flow())
