import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "safenet.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    OPENWEATHER_API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
    RESET_TOKEN_MINUTES = 30

    # Flood-risk thresholds (millimetres of rain). These are illustrative starting values:
    # ask your supervisor / the Department of Hydrology and Meteorology for real local ones.
    RISK_MEDIUM_MM_24H = 30   # rain expected in the next 24 hours
    RISK_HIGH_MM_24H = 60
    RISK_MEDIUM_MM_1H = 8     # rain falling right now (per hour)
    RISK_HIGH_MM_1H = 20
    MAX_CONTENT_LENGTH = 1024 * 1024  # reject request bodies over 1 MB
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # When you deploy over HTTPS, also set: SESSION_COOKIE_SECURE = True
