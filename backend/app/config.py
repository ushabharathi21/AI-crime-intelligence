import os
from pathlib import Path
from dotenv import load_dotenv

# Base Directory of the backend project
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./ksp_db.db")
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "default-secret-change-me")
    JWT_REFRESH_SECRET_KEY: str = os.getenv("JWT_REFRESH_SECRET_KEY", "default-refresh-secret-change-me")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 15))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 7))
    PENDING_SESSION_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("PENDING_SESSION_TOKEN_EXPIRE_MINUTES", 5))
    OTP_EXPIRE_MINUTES: int = int(os.getenv("OTP_EXPIRE_MINUTES", 5))
    
    # Parse list from comma-separated string
    cors_origins_str = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    CORS_ORIGINS: list = [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()]

    # Neo4j Settings
    NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "password")

    # Demo mode — enables /auth/otp/demo-peek and login page demo panel
    # Set DEMO_MODE=false or remove from .env before real deployment
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "false").lower() == "true"

settings = Settings()
