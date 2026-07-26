import datetime
import json
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Date, Text
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator
from app.database import Base

# --- Custom Type Decorator for SQLite/PostgreSQL Array compatibility ---
class IntegerArrayType(TypeDecorator):
    """
    Custom type for storing integer arrays.
    Compiles to native PostgreSQL ARRAY(Integer) in production,
    and falls back to a JSON-serialized TEXT column in SQLite for local testing.
    """
    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import ARRAY
            from sqlalchemy import Integer as _Int
            return dialect.type_descriptor(ARRAY(_Int))
        else:
            return dialect.type_descriptor(Text())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return []
        if dialect.name == "postgresql":
            return value
        try:
            return json.loads(value)
        except Exception:
            return []


# --- Models ---
# IMPORTANT: Officer is defined BEFORE User to resolve the circular FK dependency.

class Officer(Base):
    __tablename__ = "officers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    badge_no = Column(String, unique=True, index=True, nullable=False)
    rank = Column(String, nullable=False)            # Constable, Head Constable, Sub-Inspector, Inspector, DySP
    district = Column(String, nullable=False)        # e.g. Bengaluru Urban, Mysuru
    station = Column(String, nullable=False)         # e.g. Cubbon Park PS
    role = Column(String, nullable=False)            # System Role mapping
    cases_solved = Column(Integer, default=0)
    cases_active = Column(Integer, default=0)
    join_date = Column(Date, nullable=False)

    # Relationships (back-populated from User and FIRRecord)
    user = relationship("User", back_populates="officer", uselist=False)
    fir_records = relationship(
        "FIRRecord",
        back_populates="investigating_officer",
        foreign_keys="[FIRRecord.investigating_officer_id]"
    )


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, unique=True, index=True, nullable=False)
    role = Column(String, nullable=False)  # SCRB_ADMIN, DISTRICT_OFFICER, INVESTIGATOR, STATION_OFFICER
    district = Column(String, nullable=True)  # Jurisdictional scoping
    station = Column(String, nullable=True)   # Jurisdictional scoping
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Optional link to an Officer profile row
    officer_id = Column(Integer, ForeignKey("officers.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    otp_requests = relationship("OTPRequest", back_populates="user", cascade="all, delete-orphan")
    officer = relationship("Officer", back_populates="user", uselist=False)


class OTPRequest(Base):
    __tablename__ = "otp_requests"

    id = Column(Integer, primary_key=True, index=True)
    pending_session_token = Column(String, unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    hashed_otp = Column(String, nullable=False)
    channel = Column(String, nullable=False)  # "phone" or "email"
    attempts = Column(Integer, default=0)     # Track validation attempts, max 3
    expires_at = Column(DateTime, nullable=False)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="otp_requests")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    username = Column(String, nullable=False, index=True)
    action = Column(String, nullable=False)
    channel = Column(String, nullable=True)
    status = Column(String, nullable=False)
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    details = Column(String, nullable=True)

    # Extended columns for governance / CRUD tracking
    action_type = Column(String, nullable=True)
    resource_accessed = Column(String, nullable=True)
    resource_id = Column(String, nullable=True)


class FIRRecord(Base):
    __tablename__ = "fir_records"

    id = Column(Integer, primary_key=True, index=True)
    fir_no = Column(String, unique=True, index=True, nullable=False)
    district = Column(String, nullable=False)
    station = Column(String, nullable=False)
    crime_type = Column(String, nullable=False)
    ipc_sections = Column(String, nullable=False)
    date_reported = Column(DateTime, nullable=False)
    date_of_offence = Column(DateTime, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String, nullable=False)
    brief_facts = Column(Text, nullable=False)
    punishment_awarded = Column(Text, nullable=True)
    accused_current_status = Column(String, nullable=False)

    investigating_officer_id = Column(Integer, ForeignKey("officers.id", ondelete="SET NULL"), nullable=True)
    victim_id = Column(Integer, ForeignKey("victims.id", ondelete="SET NULL", use_alter=True), nullable=True)

    # Relationships
    investigating_officer = relationship(
        "Officer",
        back_populates="fir_records",
        foreign_keys=[investigating_officer_id]
    )
    victims = relationship("Victim", back_populates="fir", foreign_keys="[Victim.fir_id]")
    primary_victim = relationship("Victim", foreign_keys=[victim_id], post_update=True)


class Suspect(Base):
    __tablename__ = "suspects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    aliases = Column(String, nullable=True)
    known_addresses = Column(Text, nullable=True)
    linked_fir_ids = Column(IntegerArrayType, nullable=True)

    mo_patterns = relationship("MOPattern", back_populates="suspect", cascade="all, delete-orphan")


class Victim(Base):
    __tablename__ = "victims"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    contact_masked = Column(String, nullable=False)
    fir_id = Column(Integer, ForeignKey("fir_records.id", ondelete="CASCADE"), nullable=False)

    fir = relationship("FIRRecord", back_populates="victims", foreign_keys=[fir_id])


class MOPattern(Base):
    __tablename__ = "mo_patterns"

    id = Column(Integer, primary_key=True, index=True)
    suspect_id = Column(Integer, ForeignKey("suspects.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, nullable=False)
    weapon_used = Column(String, nullable=False)
    time_of_day_pattern = Column(String, nullable=False)
    location_pattern = Column(String, nullable=False)

    suspect = relationship("Suspect", back_populates="mo_patterns")
