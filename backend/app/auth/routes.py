from flask import Blueprint, jsonify, request, current_app
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import User, Village, PasswordResetToken
from app.validators import json_body, text, to_int, clean_email, password_error

auth_bp = Blueprint("auth", __name__)


def _invalid(errors):
    """422 response carrying one message per bad field."""
    return jsonify(error="Please fix the highlighted fields.", errors=errors), 422


@auth_bp.route("/register", methods=["POST"])
def register():
    data = json_body()
    errors = {}

    full_name = text(data, "full_name").strip()
    if not 2 <= len(full_name) <= 100:
        errors["full_name"] = "Name must be between 2 and 100 characters."

    email = clean_email(text(data, "email"))
    if not email:
        errors["email"] = "Enter a valid email address."
    elif User.query.filter_by(email=email).first():
        errors["email"] = "That email is already registered."

    village_id = to_int(data.get("village_id"))
    if not village_id or not db.session.get(Village, village_id):
        errors["village_id"] = "Please choose your village."

    password = text(data, "password")
    problem = password_error(password)
    if problem:
        errors["password"] = problem
    if password != text(data, "confirm"):
        errors["confirm"] = "Passwords must match."

    if errors:
        return _invalid(errors)

    user = User(full_name=full_name, email=email, village_id=village_id,
                role="reporter")  # public sign-up is always a Reporter
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # two people registering the same email at once
        db.session.rollback()
        return _invalid({"email": "That email is already registered."})
    return jsonify(message="Account created. You can log in now."), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = json_body()
    email = text(data, "email").strip().lower()
    password = text(data, "password")
    if not email or not password:
        return jsonify(error="Email and password are required."), 400

    user = User.query.filter_by(email=email).first()
    if user and user.check_password(password):
        if not user.is_active:
            return jsonify(error="This account has been deactivated. Contact an admin."), 403
        login_user(user, remember=bool(data.get("remember")))
        return jsonify(user=user.to_dict())
    return jsonify(error="Invalid email or password."), 401  # same message for both cases


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return jsonify(message="You have been logged out.")


@auth_bp.route("/me")
@login_required
def me():
    return jsonify(user=current_user.to_dict())


@auth_bp.route("/change-password", methods=["POST"])
@login_required
def change_password():
    data = json_body()
    errors = {}
    current = text(data, "current_password")
    new = text(data, "new_password")

    if not current:
        errors["current_password"] = "Current password is required."
    elif not current_user.check_password(current):
        errors["current_password"] = "Current password is incorrect."
    problem = password_error(new)
    if problem:
        errors["new_password"] = problem
    if new != text(data, "confirm"):
        errors["confirm"] = "Passwords must match."

    if errors:
        return _invalid(errors)

    current_user.set_password(new)
    db.session.commit()
    return jsonify(message="Password changed successfully.")


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    data = json_body()
    email = clean_email(text(data, "email"))
    if not email:
        return _invalid({"email": "Enter a valid email address."})

    response = {"message": "If that email is registered, a reset link has been generated."}
    user = User.query.filter_by(email=email).first()
    if user and user.is_active:
        raw = PasswordResetToken.issue(user)
        link = f"{request.host_url}reset-password.html?token={raw}"
        # No email server in this project: print the link to the console (and return it in debug mode).
        print(f"[SafeNet] Password reset link for {user.email}: {link}")
        if current_app.debug:
            response["dev_reset_link"] = link
    return jsonify(response)  # identical whether or not the account exists


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    record = PasswordResetToken.find_valid(token)
    if not record:
        return jsonify(error="That reset link is invalid or has expired."), 404
    if request.method == "GET":  # the frontend checks the link before showing the form
        return jsonify(valid=True)

    data = json_body()
    errors = {}
    password = text(data, "password")
    problem = password_error(password)
    if problem:
        errors["password"] = problem
    if password != text(data, "confirm"):
        errors["confirm"] = "Passwords must match."
    if errors:
        return _invalid(errors)

    user = record.user
    user.set_password(password)
    for t in user.reset_tokens:  # a reset invalidates every outstanding link
        t.used = True
    db.session.commit()
    return jsonify(message="Password reset. Please log in.")
