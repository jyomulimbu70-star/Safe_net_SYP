from flask import Blueprint, jsonify, abort
from flask_login import current_user

from app import db
from app.decorators import admin_required
from app.models import User, ROLES
from app.validators import json_body, text

admin_bp = Blueprint("admin", __name__)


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
