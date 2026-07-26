import random
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt, JWTError
from passlib.context import CryptContext

from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import User, OTPRequest, AuditLog
from app.schemas import (
    LoginRequest, LoginResponse, OTPSendRequest, OTPVerifyRequest, TokenResponse, UserResponse
)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("auth_router")

router = APIRouter(prefix="/auth", tags=["Authentication"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# --- Security Helpers ---
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def mask_email(email: str) -> str:
    try:
        parts = email.split("@")
        username = parts[0]
        domain = parts[1]
        if len(username) <= 1:
            masked_username = username + "***"
        else:
            masked_username = username[0] + "***"
        return f"{masked_username}@{domain}"
    except Exception:
        return "e***@ksp.gov.in"

def mask_phone(phone: str) -> str:
    try:
        # Example phone format: +91-9876543210
        if not phone:
            return "+91-98765XXXXX"
        if "-" in phone:
            prefix, num = phone.split("-", 1)
            if len(num) > 5:
                return f"{prefix}-{num[:-5]}XXXXX"
            return f"{prefix}-XXXXX"
        else:
            if len(phone) > 5:
                return f"{phone[:-5]}XXXXX"
            return "XXXXX"
    except Exception:
        return "+91-98765XXXXX"

# --- Mock Service Connectors ---
# TODO: Replace with integration to actual SMS provider (e.g. MSG91 or Twilio API)
def send_sms_otp(phone: str, otp: str):
    logger.info("*" * 60)
    logger.info(f"MOCK SMS SENT to {phone}: OTP = {otp}")
    logger.info("*" * 60)

# TODO: Replace with integration to actual SMTP server or SendGrid API
def send_email_otp(email: str, otp: str):
    logger.info("*" * 60)
    logger.info(f"MOCK EMAIL SENT to {email}: OTP = {otp}")
    logger.info("*" * 60)

# --- Audit Logger ---
async def log_audit_event(
    db: AsyncSession,
    username: str,
    action: str,
    channel: Optional[str],
    status_str: str,
    request: Request,
    details: Optional[str] = None
):
    ip_address = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")
    
    audit_log = AuditLog(
        username=username,
        action=action,
        channel=channel,
        status=status_str,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details
    )
    db.add(audit_log)
    await db.commit()

# --- Token Creation Helpers ---
def create_pending_session_token(username: str) -> str:
    # Short-lived pending token for Step 1 -> Step 3
    expire = datetime.utcnow() + timedelta(minutes=settings.PENDING_SESSION_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": username,
        "exp": expire,
        "pending": True
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")

def create_access_token(user_id: int, username: str, role: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": expire
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")

def create_refresh_token(user_id: int, username: str) -> str:
    expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "username": username,
        "exp": expire
    }
    return jwt.encode(payload, settings.JWT_REFRESH_SECRET_KEY, algorithm="HS256")

# --- Routes ---

@router.post("/login", response_model=LoginResponse)
async def login_step1(
    login_data: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    # Verify username
    result = await db.execute(select(User).filter(User.username == login_data.username))
    user = result.scalars().first()
    
    if not user or not verify_password(login_data.password, user.hashed_password):
        await log_audit_event(
            db=db,
            username=login_data.username,
            action="LOGIN_ATTEMPT",
            channel=None,
            status_str="FAILURE",
            request=request,
            details="Invalid username or password"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
        
    if not user.is_active:
        await log_audit_event(
            db=db,
            username=user.username,
            action="LOGIN_ATTEMPT",
            channel=None,
            status_str="FAILURE",
            request=request,
            details="Deactivated account"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated"
        )

    # Success: Create transient session token
    pending_token = create_pending_session_token(user.username)
    
    await log_audit_event(
        db=db,
        username=user.username,
        action="LOGIN_INITIATED",
        channel=None,
        status_str="SUCCESS",
        request=request,
        details="Credentials verified. Pending OTP selection."
    )
    
    return LoginResponse(
        pending_session_token=pending_token,
        masked_email=mask_email(user.email),
        masked_phone=mask_phone(user.phone)
    )

@router.post("/otp/send")
async def send_otp_step2(
    otp_data: OTPSendRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    try:
        payload = jwt.decode(otp_data.pending_session_token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
        if not payload.get("pending"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid session token")
        username = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expired or invalid session token")
        
    # Get user
    result = await db.execute(select(User).filter(User.username == username))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    # Generate 6-digit OTP
    otp = f"{random.randint(100000, 999999)}"
    hashed_otp = pwd_context.hash(otp)
    expires_at = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
    
    # Store/overwrite in DB
    # Check if there is an existing OTPRequest for this session
    existing_req_res = await db.execute(
        select(OTPRequest).filter(OTPRequest.pending_session_token == otp_data.pending_session_token)
    )
    existing_req = existing_req_res.scalars().first()
    
    if existing_req:
        # Reuse existing request row, reset attempts
        existing_req.hashed_otp = hashed_otp
        existing_req.channel = otp_data.channel
        existing_req.expires_at = expires_at
        existing_req.attempts = 0
        existing_req.is_verified = False
    else:
        new_otp_req = OTPRequest(
            pending_session_token=otp_data.pending_session_token,
            user_id=user.id,
            hashed_otp=hashed_otp,
            channel=otp_data.channel,
            expires_at=expires_at,
            attempts=0
        )
        db.add(new_otp_req)
        
    await db.commit()
    
    # Dispatch OTP via chosen channel
    if otp_data.channel == "phone":
        send_sms_otp(user.phone, otp)
    else:
        send_email_otp(user.email, otp)
        
    await log_audit_event(
        db=db,
        username=user.username,
        action="OTP_SENT",
        channel=otp_data.channel,
        status_str="SUCCESS",
        request=request,
        details=f"OTP dispatched via {otp_data.channel}. For testing, use code: {otp}"
    )
    
    return {"message": f"OTP successfully sent via {otp_data.channel}"}

@router.post("/otp/verify", response_model=TokenResponse)
async def verify_otp_step3(
    verify_data: OTPVerifyRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    try:
        payload = jwt.decode(verify_data.pending_session_token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
        if not payload.get("pending"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid session token")
        username = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Session expired or invalid")
        
    # Query OTPRequest
    res = await db.execute(
        select(OTPRequest).filter(OTPRequest.pending_session_token == verify_data.pending_session_token)
    )
    otp_req = res.scalars().first()
    
    if not otp_req or otp_req.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session has no active OTP request or has already been verified."
        )
        
    # Check lockouts (max 3 attempts)
    if otp_req.attempts >= 3:
        await log_audit_event(
            db=db,
            username=username,
            action="ACCOUNT_LOCKOUT",
            channel=otp_req.channel,
            status_str="LOCKED",
            request=request,
            details="Session locked due to too many failed OTP attempts. Must restart login."
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This verification session is locked due to too many failed attempts. Please login again."
        )
        
    # Check expiry
    if datetime.utcnow() > otp_req.expires_at:
        await log_audit_event(
            db=db,
            username=username,
            action="OTP_FAILED",
            channel=otp_req.channel,
            status_str="FAILURE",
            request=request,
            details="OTP code expired"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP code has expired. Please request a new one."
        )
        
    # Verify OTP
    if not pwd_context.verify(verify_data.otp, otp_req.hashed_otp):
        # Increment attempts
        otp_req.attempts += 1
        await db.commit()
        
        await log_audit_event(
            db=db,
            username=username,
            action="OTP_FAILED",
            channel=otp_req.channel,
            status_str="FAILURE",
            request=request,
            details=f"Incorrect OTP entered. Attempt {otp_req.attempts}/3."
        )
        
        if otp_req.attempts >= 3:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Verification failed. Session is now locked. Please login again."
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incorrect OTP code. {3 - otp_req.attempts} attempt(s) remaining."
        )
        
    # Success! Get user info
    result = await db.execute(select(User).filter(User.id == otp_req.user_id))
    user = result.scalars().first()
    
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive")
        
    # Generate tokens
    access_token = create_access_token(user.id, user.username, user.role)
    refresh_token = create_refresh_token(user.id, user.username)
    
    # Invalidate OTPRequest session
    otp_req.is_verified = True
    await db.commit()
    
    # Set Refresh Token in secure HTTP-only cookie
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    )
    
    await log_audit_event(
        db=db,
        username=user.username,
        action="OTP_VERIFIED",
        channel=otp_req.channel,
        status_str="SUCCESS",
        request=request,
        details="MFA verification successful. Access tokens issued."
    )
    
    return TokenResponse(access_token=access_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_access_token(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing"
        )
        
    try:
        payload = jwt.decode(refresh_token, settings.JWT_REFRESH_SECRET_KEY, algorithms=["HS256"])
        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        user_id = int(user_id_str)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Expired or invalid refresh token"
        )
        
    result = await db.execute(select(User).filter(User.id == user_id))
    user = result.scalars().first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
        
    # Re-issue both tokens (token rotation)
    access_token = create_access_token(user.id, user.username, user.role)
    new_refresh_token = create_refresh_token(user.id, user.username)
    
    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        secure=False,  # Set to True in production
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    )
    
    return TokenResponse(access_token=access_token)


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("refresh_token")
    return {"message": "Successfully logged out"}


@router.get("/otp/demo-peek")
async def demo_peek_otp(
    pending_session_token: str,
    db: AsyncSession = Depends(get_db)
):
    """
    DEMO-ONLY endpoint — returns the current valid OTP for a pending session.

    Protected by DEMO_MODE setting. Returns HTTP 403 if DEMO_MODE is false.
    NEVER expose this in production. Only for hackathon/judging sessions.
    """
    if not settings.DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is disabled. It is only available in DEMO_MODE."
        )

    # Validate the pending session token
    try:
        payload = jwt.decode(pending_session_token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
        if not payload.get("pending"):
            raise HTTPException(status_code=400, detail="Invalid session token")
    except JWTError:
        raise HTTPException(status_code=400, detail="Expired or invalid session token")

    # Look up the OTP request
    res = await db.execute(
        select(OTPRequest).filter(OTPRequest.pending_session_token == pending_session_token)
    )
    otp_req = res.scalars().first()

    if not otp_req or otp_req.is_verified:
        raise HTTPException(
            status_code=404,
            detail="No active OTP request found for this session. Please send OTP first."
        )

    if datetime.utcnow() > otp_req.expires_at:
        raise HTTPException(
            status_code=400,
            detail="OTP has expired. Please request a new one."
        )

    # Return the HASHED otp — we can't reverse bcrypt, so we generate a fresh one
    # and overwrite the stored hash so it stays valid
    fresh_otp = f"{random.randint(100000, 999999)}"
    otp_req.hashed_otp = pwd_context.hash(fresh_otp)
    otp_req.attempts = 0  # Reset attempts for demo
    await db.commit()

    logger.info(f"[DEMO] OTP peeked and reset for session. New OTP: {fresh_otp}")

    return {
        "demo_otp": fresh_otp,
        "warning": "DEMO MODE ONLY — This endpoint must be disabled before real deployment.",
        "expires_at": otp_req.expires_at.isoformat()
    }


# --- Dependency Middleware ---
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
        if payload.get("pending"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Complete your MFA verification process first."
            )
        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Malformed token claims"
            )
        user_id = int(user_id_str)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Signature expired or invalid credentials"
        )
        
    result = await db.execute(select(User).filter(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session owner does not exist."
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account has been locked."
        )
    return user


class RoleChecker:
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Resource forbidden. Required roles: {', '.join(self.allowed_roles)}"
            )
        return current_user
