from datetime import datetime

from flask import Blueprint, jsonify, request, abort
from flask_login import current_user, login_required
from sqlalchemy import case, or_

from app import db
from app.decorators import admin_required
from app.models import (ReliefReport, ReliefAssistance, Village, User,
                        NEED_TYPES, REPORT_STATUS, ASSISTANCE_STATUS)
from app.serializers import report_dict, assistance_dict
from app.validators import json_body, text, to_int

reports_bp = Blueprint("reports", __name__)

URGENCIES = ("low", "medium", "high")


def _invalid(errors):
    return jsonify(error="Please fix the highlighted fields.", errors=errors), 422


def _like(term):
    """Escape % and _ so people can search for them literally."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _load(report_id):
    """A report the current user may see: their own, or any if they are an admin. Others get a 404."""
    report = db.session.get(ReliefReport, report_id)
    if report is None or (not current_user.is_admin and report.user_id != current_user.id):
        abort(404)
    return report


def _validate(data):
    errors = {}
    need_type = text(data, "need_type")
    urgency = text(data, "urgency")
    description = text(data, "description").strip()
    village_id = to_int(data.get("village_id")) or current_user.village_id

    if need_type not in NEED_TYPES:
        errors["need_type"] = "Choose what is needed."
    if urgency not in URGENCIES:
        errors["urgency"] = "Choose how urgent it is."
    if not 5 <= len(description) <= 2000:
        errors["description"] = "Describe the situation in 5 to 2000 characters."
    if not village_id or not db.session.get(Village, village_id):
        errors["village_id"] = "Please choose a village."
    return errors, {"need_type": need_type, "urgency": urgency,
                    "description": description, "village_id": village_id}


@reports_bp.route("/options")
@login_required
def options():
    return jsonify(need_types=list(NEED_TYPES), urgencies=list(URGENCIES),
                   statuses=list(REPORT_STATUS), assistance_statuses=list(ASSISTANCE_STATUS))


@reports_bp.route("")
@login_required
def list_reports():
    q = ReliefReport.query
    if not current_user.is_admin:
        q = q.filter(ReliefReport.user_id == current_user.id)

    args = request.args
    if args.get("status") in REPORT_STATUS:
        q = q.filter(ReliefReport.status == args["status"])
    if args.get("need_type") in NEED_TYPES:
        q = q.filter(ReliefReport.need_type == args["need_type"])
    if args.get("urgency") in URGENCIES:
        q = q.filter(ReliefReport.urgency == args["urgency"])
    village_id = to_int(args.get("village_id"))
    if village_id:
        q = q.filter(ReliefReport.village_id == village_id)

    term = (args.get("q") or "").strip()[:100]
    if term:
        pattern = _like(term)
        q = (q.join(User, ReliefReport.user_id == User.id)
              .join(Village, ReliefReport.village_id == Village.id)
              .filter(or_(ReliefReport.description.ilike(pattern, escape="\\"),
                          User.full_name.ilike(pattern, escape="\\"),
                          Village.name.ilike(pattern, escape="\\"))))

    sort = args.get("sort", "new")
    if sort == "old":
        order = [ReliefReport.created_at.asc(), ReliefReport.id.asc()]
    elif sort == "urgent":  # pending first, then high -> low urgency, newest first
        order = [case((ReliefReport.status == "pending", 0), else_=1),
                 case((ReliefReport.urgency == "high", 0), (ReliefReport.urgency == "medium", 1), else_=2),
                 ReliefReport.created_at.desc()]
    else:
        order = [ReliefReport.created_at.desc(), ReliefReport.id.desc()]

    page = max(to_int(args.get("page")) or 1, 1)
    per_page = min(max(to_int(args.get("per_page")) or 10, 1), 50)
    total = q.count()
    items = q.order_by(*order).offset((page - 1) * per_page).limit(per_page).all()
    return jsonify(reports=[report_dict(r) for r in items], total=total, page=page,
                   pages=max((total + per_page - 1) // per_page, 1))


@reports_bp.route("", methods=["POST"])
@login_required
def create_report():
    errors, clean = _validate(json_body())
    if errors:
        return _invalid(errors)
    report = ReliefReport(user_id=current_user.id, **clean)
    db.session.add(report)
    db.session.commit()
    return jsonify(message="Relief report submitted.", report=report_dict(report)), 201


@reports_bp.route("/<int:report_id>")
@login_required
def get_report(report_id):
    return jsonify(report=report_dict(_load(report_id), with_assistance=True))


@reports_bp.route("/<int:report_id>", methods=["POST"])
@login_required
def edit_report(report_id):
    report = _load(report_id)
    if not current_user.is_admin and report.status != "pending":
        return jsonify(error="A resolved report can no longer be edited."), 403
    errors, clean = _validate(json_body())
    if errors:
        return _invalid(errors)
    for field, value in clean.items():
        setattr(report, field, value)
    db.session.commit()
    return jsonify(message="Report updated.", report=report_dict(report))


@reports_bp.route("/<int:report_id>/delete", methods=["POST"])
@login_required
def delete_report(report_id):
    report = _load(report_id)
    if not current_user.is_admin and report.status != "pending":
        return jsonify(error="A resolved report can no longer be deleted."), 403
    db.session.delete(report)  # its assistance records go with it
    db.session.commit()
    return jsonify(message="Report deleted.")


@reports_bp.route("/<int:report_id>/status", methods=["POST"])
@admin_required
def set_status(report_id):
    report = _load(report_id)
    status = text(json_body(), "status")
    if status not in REPORT_STATUS:
        return jsonify(error="Invalid status."), 400
    report.status = status
    report.resolved_at = datetime.utcnow() if status == "resolved" else None
    db.session.commit()
    return jsonify(message=f"Report marked as {status}.", report=report_dict(report))


@reports_bp.route("/<int:report_id>/assistance", methods=["POST"])
@admin_required
def add_assistance(report_id):
    report = _load(report_id)
    data = json_body()
    errors = {}
    kind = text(data, "assistance_type").strip()
    notes = text(data, "notes").strip()
    status = text(data, "status") or "planned"
    if not 2 <= len(kind) <= 30:
        errors["assistance_type"] = "Describe the help in 2 to 30 characters, e.g. Food packs."
    if len(notes) > 1000:
        errors["notes"] = "Notes can be at most 1000 characters."
    if status not in ASSISTANCE_STATUS:
        errors["status"] = "Invalid status."
    if errors:
        return _invalid(errors)
    item = ReliefAssistance(report_id=report.id, admin_id=current_user.id,
                            assistance_type=kind, notes=notes or None, status=status)
    db.session.add(item)
    db.session.commit()
    return jsonify(message="Assistance recorded.", assistance=assistance_dict(item)), 201


@reports_bp.route("/<int:report_id>/assistance/<int:assistance_id>", methods=["POST"])
@admin_required
def update_assistance(report_id, assistance_id):
    item = db.session.get(ReliefAssistance, assistance_id)
    if item is None or item.report_id != report_id:
        abort(404)
    data = json_body()
    if "status" in data:
        status = text(data, "status")
        if status not in ASSISTANCE_STATUS:
            return jsonify(error="Invalid status."), 400
        item.status = status
    if "notes" in data:
        notes = text(data, "notes").strip()
        if len(notes) > 1000:
            return jsonify(error="Notes can be at most 1000 characters."), 400
        item.notes = notes or None
    db.session.commit()
    return jsonify(message="Assistance updated.", assistance=assistance_dict(item))
