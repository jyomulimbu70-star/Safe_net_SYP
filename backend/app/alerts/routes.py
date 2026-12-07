from flask import Blueprint, jsonify, abort
from flask_login import current_user, login_required

from app import db
from app.decorators import admin_required
from app.models import Alert, Notification, Village, ALERT_LEVELS
from app.flood import create_alert
from app.serializers import alert_dict, iso
from app.validators import json_body, text, to_int

alerts_bp = Blueprint("alerts", __name__)
notifications_bp = Blueprint("notifications", __name__)


@alerts_bp.route("")
@login_required
def list_alerts():
    """Admins see every alert. Everyone else sees the alerts for their own village."""
    q = Alert.query
    if not current_user.is_admin:
        if not current_user.village_id:
            return jsonify(alerts=[])
        q = q.filter(Alert.village_id == current_user.village_id)
    alerts = q.order_by(Alert.created_at.desc(), Alert.id.desc()).limit(100).all()
    return jsonify(alerts=[alert_dict(a) for a in alerts], levels=list(ALERT_LEVELS))


@alerts_bp.route("", methods=["POST"])
@admin_required
def send_alert():
    data = json_body()
    errors = {}
    village = db.session.get(Village, to_int(data.get("village_id")) or 0)
    level = text(data, "level")
    message = text(data, "message").strip()
    if village is None:
        errors["village_id"] = "Please choose a village."
    if level not in ALERT_LEVELS:
        errors["level"] = "Choose a level."
    if not 5 <= len(message) <= 500:
        errors["message"] = "Write the warning in 5 to 500 characters."
    if errors:
        return jsonify(error="Please fix the highlighted fields.", errors=errors), 422
    alert = create_alert(village, level, message, created_by=current_user.id, source="manual")
    db.session.commit()
    return jsonify(message=f"Alert sent to {alert.recipient_count} people in {village.name}.",
                   alert=alert_dict(alert)), 201


@alerts_bp.route("/<int:alert_id>/deactivate", methods=["POST"])
@admin_required
def deactivate_alert(alert_id):
    alert = db.session.get(Alert, alert_id) or abort(404)
    alert.is_active = False
    db.session.commit()
    return jsonify(message="Alert closed.", alert=alert_dict(alert))


# ---------------------------------------------------------------- notifications

def _mine():
    return Notification.query.filter_by(user_id=current_user.id)


@notifications_bp.route("")
@login_required
def list_notifications():
    rows = _mine().order_by(Notification.sent_at.desc(), Notification.id.desc()).limit(50).all()
    return jsonify(notifications=[{"id": n.id, "is_read": n.is_read, "sent_at": iso(n.sent_at),
                                   "alert": alert_dict(n.alert)} for n in rows])


@notifications_bp.route("/unread-count")
@login_required
def unread_count():
    return jsonify(count=_mine().filter_by(is_read=False).count())


@notifications_bp.route("/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_read(notification_id):
    n = _mine().filter_by(id=notification_id).first() or abort(404)
    n.is_read = True
    db.session.commit()
    return jsonify(message="Marked as read.")


@notifications_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    _mine().filter_by(is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify(message="All notifications marked as read.")
