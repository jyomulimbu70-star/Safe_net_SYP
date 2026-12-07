"""Check rainfall for every village and update flood risk.

Usage (from the backend/ folder):  python check_weather.py
Run it every hour with Windows Task Scheduler (or cron) to keep risk levels fresh.
"""
from app import create_app
from app.models import Village
from app.flood import check_village
from app.weather import WeatherError

app = create_app()

with app.app_context():
    for village in Village.query.order_by(Village.name).all():
        try:
            result = check_village(village)
        except WeatherError as e:
            print(f"{village.name}: FAILED - {e}")
            if e.fatal:
                break
            continue
        note = "  -> ALERT SENT" if result["alert"] else ""
        print(f"{village.name}: {result['reading'].rainfall_mm} mm / 24h -> {result['risk'].upper()}{note}")
