from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    pending_session_token: str
    masked_email: str
    masked_phone: str

class OTPSendRequest(BaseModel):
    pending_session_token: str
    channel: str = Field(..., pattern="^(phone|email)$")

class OTPVerifyRequest(BaseModel):
    pending_session_token: str
    otp: str = Field(..., min_length=6, max_length=6, pattern="^[0-9]+$")

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    phone: str
    role: str
    district: Optional[str] = None
    station: Optional[str] = None
    officer_id: Optional[int] = None
    is_active: bool

    class Config:
        from_attributes = True

class AuditLogResponse(BaseModel):
    id: int
    timestamp: datetime
    username: str
    action: str
    channel: Optional[str] = None
    status: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    details: Optional[str] = None
    action_type: Optional[str] = None
    resource_accessed: Optional[str] = None
    resource_id: Optional[str] = None

    class Config:
        from_attributes = True

# --- New Schemas for Phase 3 ---

class OfficerMinResponse(BaseModel):
    id: int
    name: str
    badge_no: str
    rank: str
    district: str
    station: str

    class Config:
        from_attributes = True

class VictimMinResponse(BaseModel):
    id: int
    name: str
    contact_masked: str

    class Config:
        from_attributes = True

class FIRDetailResponse(BaseModel):
    id: int
    fir_no: str
    district: str
    station: str
    crime_type: str
    ipc_sections: str
    date_reported: datetime
    date_of_offence: datetime
    latitude: float
    longitude: float
    status: str
    brief_facts: str
    punishment_awarded: Optional[str] = None
    accused_current_status: str
    investigating_officer_id: Optional[int] = None
    victim_id: Optional[int] = None
    
    # Embedded relationships
    investigating_officer: Optional[OfficerMinResponse] = None
    victims: List[VictimMinResponse] = []

    class Config:
        from_attributes = True

class FIRMinResponse(BaseModel):
    id: int
    fir_no: str
    district: str
    station: str
    crime_type: str
    date_reported: datetime
    status: str

    class Config:
        from_attributes = True
