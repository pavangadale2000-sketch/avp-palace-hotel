import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    IS_PRODUCTION = os.getenv("FLASK_ENV", "development").lower() == "production"
    _DEV_FALLBACK_SECRET = "avp_palace_hotel_default_secret_key_change_me"
    SECRET_KEY = os.getenv("SECRET_KEY", "" if IS_PRODUCTION else _DEV_FALLBACK_SECRET).strip()
    
    # Database Configuration
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", 3306))
    DB_NAME = os.getenv("DB_NAME", "avp_palace_hotel")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_SSL_MODE = os.getenv("DB_SSL_MODE", "").strip()
    DB_SSL_CA = os.getenv("DB_SSL_CA", "").strip()
    DB_CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", 10))
    
    # Flask Session & Security
    SESSION_COOKIE_NAME = "avp_palace_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv(
        "SESSION_COOKIE_SECURE",
        "true" if IS_PRODUCTION else "false"
    ).lower() in ("1", "true", "yes")
    PREFERRED_URL_SCHEME = "https" if IS_PRODUCTION else "http"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    
    # WTForms CSRF
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    
    # Hotel Brand Info
    HOTEL_NAME = "AVP PALACE"
    HOTEL_SUBTITLE = "HOTEL MANAGEMENT SYSTEM"
    HOTEL_ADDRESS = "AVP Palace Boulevard, Heritage Road, City Center"
    HOTEL_PHONE = "+91 98765 43210"
    HOTEL_EMAIL = "contact@avppalace.com"
    HOTEL_CURRENCY = "₹"
    HOTEL_TIMEZONE = "Asia/Kolkata"

    # Gemini API Configuration
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")

