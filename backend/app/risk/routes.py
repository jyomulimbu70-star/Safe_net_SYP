from flask import Blueprint, jsonify, abort, request
from flask_login import current_user

from app import db
from app.decorators import admin_required
from app.models import Alert, RainfallReading, Village
from app.flood import check_village, record_reading
from app.serializers import iso, reading_dict
from app.validators import json_body, to_float, to_int
from app.weather import WeatherError

risk_bp = Blueprint("risk", __name__)


def _summary_message(village, result):
    reading = result["reading"]
    text = f"{village.name}: about {reading.rainfall_mm:g} mm expected in 24 hours, so risk is {result['risk'].upper()}."
    if result["alert"]:
        text += f" A danger alert was sent to {result['alert'].recipient_count} people."
    return text


@risk_bp.route("/map")
def risk_map():
    """Public: every village with its current risk, for the map page."""
    villages = Village.query.order_by(Village.name).all()
    out = []
    summary = {"low": 0, "medium": 0, "high": 0}
    for v in villages:
        latest = (RainfallReading.query.filter_by(village_id=v.id)
                  .order_by(RainfallReading.recorded_at.desc(), RainfallReading.id.desc()).first())
        data = v.to_dict()
        data["last_checked"] = iso(v.last_checked)
        data["rainfall_mm"] = latest.rainfall_mm if latest else None
        data["active_alerts"] = Alert.query.filter_by(village_id=v.id, is_active=True).count()
        out.append(data)
        summary[v.current_risk] = summary.get(v.current_risk, 0) + 1
    return jsonify(villages=out, summary=summary)


@risk_bp.route("/villages/<int:village_id>/readings")
def readings(village_id):
    """Public: the latest rainfall readings for one village (oldest first, ready for a chart)."""
    village = db.session.get(Village, village_id) or abort(404)
    limit = min(max(to_int(request.args.get("limit")) or 24, 1), 200)
    rows = (RainfallReading.query.filter_by(village_id=village.id)
            .order_by(RainfallReading.recorded_at.desc(), RainfallReading.id.desc()).limit(limit).all())
    return jsonify(village=village.to_dict(), readings=[reading_dict(r) for r in reversed(rows)])


@risk_bp.route("/villages/<int:village_id>/check", methods=["POST"])
@admin_required
def check_one(village_id):
    village = db.session.get(Village, village_id) or abort(404)
    try:
        result = check_village(village, created_by=current_user.id)
    except WeatherError as e:
        return jsonify(error=str(e)), 502
    return jsonify(message=_summary_message(village, result), risk=result["risk"],
                   rainfall_mm=result["reading"].rainfall_mm, alert_sent=bool(result["alert"]))


@risk_bp.route("/check-all", methods=["POST"])
@admin_required
def check_all():
    checked = 0
    alerts = 0
    failures = []
    for village in Village.query.order_by(Village.name).all():
        try:
            result = check_village(village, created_by=current_user.id)
        except WeatherError as e:
            failures.append({"village": village.name, "error": str(e)})
            if e.fatal:  # bad key / no internet: the other villages would fail the same way
                break
            continue
        checked += 1
        alerts += 1 if result["alert"] else 0

    message = f"Checked {checked} village(s); {alerts} new alert(s)."
    if failures:
        message += f" {len(failures)} failed: {failures[0]['error']}"
    if checked == 0 and failures:
        return jsonify(error=message, failures=failures), 502
    return jsonify(message=message, checked=checked, alerts=alerts, failures=failures)


@risk_bp.route("/villages/<int:village_id>/manual", methods=["POST"])
@admin_required
def manual_reading(village_id):
    """Enter a rainfall figure by hand (for example from a local rain gauge, or to demo the app)."""
    village = db.session.get(Village, village_id) or abort(404)
    data = json_body()
    mm = to_float(data.get("rainfall_mm"))
    if mm is None or not 0 <= mm <= 1000:
        return jsonify(error="Enter the expected rainfall in mm, between 0 and 1000.",
                       errors={"rainfall_mm": "Enter a number between 0 and 1000."}), 422
    rain_1h = to_float(data.get("rain_1h"))
    if rain_1h is None or not 0 <= rain_1h <= 300:
        rain_1h = 0.0
    result = record_reading(village, mm, rain_1h, created_by=current_user.id)
    return jsonify(message=_summary_message(village, result), risk=result["risk"],
                   rainfall_mm=result["reading"].rainfall_mm, alert_sent=bool(result["alert"]))
