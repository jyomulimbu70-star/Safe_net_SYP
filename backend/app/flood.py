"""Flood-risk calculation, and the alerts / notifications it triggers. (Routes live in app/risk/.)"""
from datetime import datetime

from flask import current_app
from sqlalchemy import or_

from app import db
from app.models import Alert, Notification, RainfallReading, User
from app.weather import fetch_rainfall


def risk_from_rainfall(rain_24h, rain_1h=0.0):
    """Low / medium / high from expected rain (next 24 h) and rain falling now (per hour)."""
    cfg = current_app.config
    if rain_24h >= cfg["RISK_HIGH_MM_24H"] or rain_1h >= cfg["RISK_HIGH_MM_1H"]:
        return "high"
    if rain_24h >= cfg["RISK_MEDIUM_MM_24H"] or rain_1h >= cfg["RISK_MEDIUM_MM_1H"]:
        return "medium"
    return "low"


def create_alert(village, level, message, created_by=None, source="auto"):
    """Add an alert and an in-app notification for everyone in the village plus every admin.
    Does not commit: the caller does."""
    alert = Alert(village_id=village.id, level=level, message=message, source=source, created_by=created_by)
    db.session.add(alert)
    db.session.flush()  # gives the alert an id
    recipients = User.query.filter(User.is_active.is_(True),
                                   or_(User.village_id == village.id, User.role == "admin")).all()
    for user in recipients:
        db.session.add(Notification(alert_id=alert.id, user_id=user.id, channel="in_app"))
    alert.recipient_count = len(recipients)  # plain attribute, only used for the API answer
    return alert


def record_reading(village, rain_24h, rain_1h=0.0, created_by=None):
    """Store a rainfall reading, update the village's risk, and raise an alert when it becomes HIGH."""
    previous = village.current_risk
    level = risk_from_rainfall(rain_24h, rain_1h)

    reading = RainfallReading(village_id=village.id, rainfall_mm=round(rain_24h, 1), risk_level=level)
    db.session.add(reading)
    village.current_risk = level
    village.last_checked = datetime.utcnow()

    alert = None
    if level == "high" and previous != "high":
        alert = create_alert(
            village, "danger",
            f"High flood risk in {village.name}: about {rain_24h:.0f} mm of rain is expected in the next "
            "24 hours. Stay away from rivers, move valuables and family to higher ground if water rises, "
            "and follow your ward office's instructions.",
            created_by=created_by, source="auto")
    elif level != "high":
        # The danger has passed: close the automatic warnings for this village.
        Alert.query.filter_by(village_id=village.id, source="auto", is_active=True).update({"is_active": False})

    db.session.commit()
    return {"reading": reading, "previous_risk": previous, "risk": level, "alert": alert}


def check_village(village, created_by=None):
    """Ask OpenWeatherMap about one village and record the result. May raise WeatherError."""
    data = fetch_rainfall(village.latitude, village.longitude, current_app.config["OPENWEATHER_API_KEY"])
    return record_reading(village, data["rain_24h"], data["rain_1h"], created_by=created_by)
