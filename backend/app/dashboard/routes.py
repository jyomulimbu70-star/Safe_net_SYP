from datetime import datetime, timedelta

from flask import Blueprint, jsonify
from flask_login import current_user, login_required
from sqlalchemy import func

from app import db
from app.models import Alert, ReliefReport, User, Village, NEED_TYPES, REPORT_STATUS
from app.reports.routes import URGENCIES
from app.serializers import alert_dict, iso, report_dict

dashboard_bp = Blueprint("dashboard", __name__)


def _counts(column, keys, query=None):
    """{key: number of reports} with a 0 for every key that has none."""
    q = query if query is not None else db.session.query(column, func.count(ReliefReport.id))
    rows = dict(q.group_by(column).all())
    return {k: rows.get(k, 0) for k in keys}


@dashboard_bp.route("")
@login_required
def dashboard():
    return jsonify(_admin_view() if current_user.is_admin else _reporter_view())


def _admin_view():
    villages = Village.query.order_by(Village.name).all()
    risk = {"low": 0, "medium": 0, "high": 0}
    for v in villages:
        risk[v.current_risk] = risk.get(v.current_risk, 0) + 1

    by_status = _counts(ReliefReport.status, REPORT_STATUS)
    by_need = _counts(ReliefReport.need_type, NEED_TYPES)
    by_urgency = _counts(ReliefReport.urgency, URGENCIES)

    today = datetime.utcnow().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    since = datetime(days[0].year, days[0].month, days[0].day)
    per_day = {d: 0 for d in days}
    for (created,) in db.session.query(ReliefReport.created_at).filter(ReliefReport.created_at >= since):
        if created and created.date() in per_day:
            per_day[created.date()] += 1

    recent = ReliefReport.query.order_by(ReliefReport.created_at.desc(), ReliefReport.id.desc()).limit(5).all()
    active = (Alert.query.filter_by(is_active=True)
              .order_by(Alert.created_at.desc(), Alert.id.desc()).limit(5).all())
    return {
        "role": "admin",
        "stats": {"users": User.query.count(), "villages": len(villages),
                  "pending": by_status["pending"], "resolved": by_status["resolved"],
                  "active_alerts": Alert.query.filter_by(is_active=True).count()},
        "risk": risk,
        "by_need": by_need,
        "by_urgency": by_urgency,
        "by_status": by_status,
        "per_day": {"labels": [d.isoformat() for d in days], "values": list(per_day.values())},
        "at_risk": [dict(v.to_dict(), last_checked=iso(v.last_checked))
                    for v in villages if v.current_risk in ("medium", "high")],
        "villages": [{"id": v.id, "name": v.name} for v in villages],
        "recent_reports": [report_dict(r) for r in recent],
        "active_alerts": [alert_dict(a) for a in active],
    }


def _reporter_view():
    mine = ReliefReport.query.filter_by(user_id=current_user.id)
    by_status = _counts(ReliefReport.status, REPORT_STATUS,
                        db.session.query(ReliefReport.status, func.count(ReliefReport.id))
                        .filter(ReliefReport.user_id == current_user.id))
    village = current_user.village
    alerts = []
    if village:
        alerts = (Alert.query.filter_by(village_id=village.id, is_active=True)
                  .order_by(Alert.created_at.desc(), Alert.id.desc()).limit(3).all())
    recent = mine.order_by(ReliefReport.created_at.desc(), ReliefReport.id.desc()).limit(5).all()
    return {
        "role": "reporter",
        "village": dict(village.to_dict(), last_checked=iso(village.last_checked)) if village else None,
        "my_reports": by_status,
        "recent_reports": [report_dict(r) for r in recent],
        "active_alerts": [alert_dict(a) for a in alerts],
    }
