import math

from flask import Blueprint, jsonify, abort
from flask_login import current_user
from sqlalchemy import func

from app import db
from app.decorators import admin_required
from app.models import User, Village, ROLES
from app.serializers import iso
from app.validators import json_body, text

admin_bp = Blueprint("admin", __name__)

# Villages must be inside Nepal. This also catches latitude/longitude typed the wrong way round.
NEPAL_LAT = (26.0, 31.0)
NEPAL_LON = (80.0, 89.0)


# ---------------------------------------------------------------- users

@admin_bp.route("/users")
@admin_required
def users():
    all_users = User.query.order_by(User.created_at.desc()).all()
    return jsonify(users=[u.to_dict() for u in all_users],
                   roles=list(ROLES),
                   current_user_id=current_user.id)


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id):
    user = db.session.get(User, user_id) or abort(404)
    new_role = text(json_body(), "role")
    if new_role not in ROLES:
        return jsonify(error="Invalid role."), 400
    if user.id == current_user.id:
        return jsonify(error="You cannot change your own role."), 400
    user.role = new_role
    db.session.commit()
    return jsonify(message=f"{user.full_name} is now a {new_role}.", user=user.to_dict())


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_active(user_id):
    user = db.session.get(User, user_id) or abort(404)
    if user.id == current_user.id:
        return jsonify(error="You cannot deactivate your own account."), 400
    user.is_active = not user.is_active
    db.session.commit()
    state = "activated" if user.is_active else "deactivated"
    return jsonify(message=f"{user.full_name} {state}.", user=user.to_dict())


# ------------------------------------------------------------- villages

def _to_float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _check_village(data, village_id=None):
    """Validate the form data. Returns (errors, cleaned_values)."""
    errors = {}
    name = text(data, "name").strip()
    district = text(data, "district").strip()
    lat = _to_float(data.get("latitude"))
    lon = _to_float(data.get("longitude"))

    if not 2 <= len(name) <= 100:
        errors["name"] = "Village name must be between 2 and 100 characters."
    if not 2 <= len(district) <= 100:
        errors["district"] = "District must be between 2 and 100 characters."
    if lat is None or not NEPAL_LAT[0] <= lat <= NEPAL_LAT[1]:
        errors["latitude"] = f"Latitude must be a number between {NEPAL_LAT[0]:g} and {NEPAL_LAT[1]:g} (Nepal)."
    if lon is None or not NEPAL_LON[0] <= lon <= NEPAL_LON[1]:
        errors["longitude"] = f"Longitude must be a number between {NEPAL_LON[0]:g} and {NEPAL_LON[1]:g} (Nepal)."

    if not errors:  # no two villages with the same name in the same district
        same = Village.query.filter(func.lower(Village.name) == name.lower(),
                                    func.lower(Village.district) == district.lower())
        if village_id:
            same = same.filter(Village.id != village_id)
        if same.first():
            errors["name"] = "That village already exists in this district."

    return errors, {"name": name, "district": district, "latitude": lat, "longitude": lon}


def _invalid(errors):
    return jsonify(error="Please fix the highlighted fields.", errors=errors), 422


@admin_bp.route("/villages")
@admin_required
def list_villages():
    villages = Village.query.order_by(Village.name).all()
    return jsonify(villages=[dict(v.to_dict(), last_checked=iso(v.last_checked)) for v in villages])


@admin_bp.route("/villages", methods=["POST"])
@admin_required
def add_village():
    errors, clean = _check_village(json_body())
    if errors:
        return _invalid(errors)
    village = Village(**clean)
    db.session.add(village)
    db.session.commit()
    return jsonify(message=f"{village.name} added.", village=village.to_dict()), 201


@admin_bp.route("/villages/<int:village_id>", methods=["POST"])
@admin_required
def edit_village(village_id):
    village = db.session.get(Village, village_id) or abort(404)
    errors, clean = _check_village(json_body(), village_id=village.id)
    if errors:
        return _invalid(errors)
    for field, value in clean.items():
        setattr(village, field, value)
    db.session.commit()
    return jsonify(message=f"{village.name} updated.", village=village.to_dict())


@admin_bp.route("/villages/<int:village_id>/delete", methods=["POST"])
@admin_required
def delete_village(village_id):
    village = db.session.get(Village, village_id) or abort(404)
    # Never delete a village that people, reports, alerts or campaigns still point to.
    if village.users or village.reports or village.alerts or village.campaigns:
        return jsonify(error=f"{village.name} is still used by users, reports, alerts or campaigns, "
                             "so it cannot be deleted."), 409
    name = village.name
    db.session.delete(village)  # its rainfall readings are removed with it
    db.session.commit()
    return jsonify(message=f"{name} deleted.")
