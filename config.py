import os
import secrets
from datetime import timedelta


def _load_local_env():
    """Load environment variables from .env file if it exists."""
    # Load `.env` relative to this file so it works regardless of the current working directory.
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        return

    with open(env_path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_local_env()


class Config:
    """Flask application configuration.
    
    Supports both SQLite (default for development) and MySQL (recommended for production).
    
    DATABASE_URL Examples:
    - SQLite: sqlite:///placement_db_sqlite3.db
    - MySQL:  mysql+pymysql://user:password@localhost:3306/placement_db
    """
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
    SECRET_KEY = os.getenv("SECRET_KEY")
    if not SECRET_KEY and DEBUG:
        SECRET_KEY = secrets.token_urlsafe(32)
    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY must be configured in environment variables.")

    # Database Configuration
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///placement_db_sqlite3.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = not DEBUG
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(5 * 1024 * 1024)))
    
    # MySQL-specific connection pooling (ignored for SQLite)
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,  # Verify connections before using
        "pool_recycle": 3600,   # Recycle connections after 1 hour
        "pool_size": 10,        # Connection pool size
        "max_overflow": 20,     # Maximum overflow connections
    }
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"
    MAIL_HOST = os.getenv("MAIL_HOST", os.getenv("MAIL_SERVER", "")).strip()
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "").strip()
    # Gmail App Passwords are often copied with spaces; normalize them.
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "").strip().replace(" ", "")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "1") == "1"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "0") == "1"
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "").strip()
    if not MAIL_DEFAULT_SENDER:
        MAIL_DEFAULT_SENDER = MAIL_USERNAME
    # Sensible default for Gmail when host isn't configured.
    if (not MAIL_HOST) and MAIL_USERNAME.lower().endswith("@gmail.com"):
        MAIL_HOST = "smtp.gmail.com"

    # Flask-Mail canonical keys (kept in sync with existing MAIL_* env keys)
    MAIL_SERVER = MAIL_HOST
    MAIL_DEBUG = os.getenv("MAIL_DEBUG", "1" if DEBUG else "0") == "1"
    MAIL_MAX_EMAILS = int(os.getenv("MAIL_MAX_EMAILS", "20"))
    MAIL_SUPPRESS_SEND = os.getenv("MAIL_SUPPRESS_SEND", "0") == "1"
    COLLEGE_NAME = os.getenv("COLLEGE_NAME", "CEC Placement Administration")
