"""Turn database rows into JSON-friendly dicts. Dates are UTC and end in 'Z' so browsers show local time."""
from app import db
from app.models import User


def iso(dt):
    return dt.isoformat() + "Z" if dt else None


def money(value):
    return float(value) if value is not None else 0.0


def reading_dict(r):
    return {"id": r.id, "village_id": r.village_id, "rainfall_mm": r.rainfall_mm,
            "risk_level": r.risk_level, "recorded_at": iso(r.recorded_at)}


def alert_dict(a):
    if a.source == "auto" or a.created_by is None:
        by = "System"
    else:
        creator = db.session.get(User, a.created_by)
        by = creator.full_name if creator else "Admin"
    return {"id": a.id, "village_id": a.village_id, "village": a.village.name, "level": a.level,
            "message": a.message, "source": a.source, "is_active": a.is_active,
            "created_by": by, "created_at": iso(a.created_at)}


def assistance_dict(a):
    return {"id": a.id, "report_id": a.report_id, "assistance_type": a.assistance_type,
            "notes": a.notes or "", "status": a.status,
            "admin": a.admin.full_name if a.admin else "Admin", "created_at": iso(a.created_at)}


def report_dict(r, with_assistance=False):
    data = {"id": r.id, "user_id": r.user_id, "reporter": r.author.full_name,
            "village_id": r.village_id, "village": r.village.name,
            "need_type": r.need_type, "description": r.description, "urgency": r.urgency,
            "status": r.status, "created_at": iso(r.created_at), "resolved_at": iso(r.resolved_at),
            "assistance_count": len(r.assistance)}
    if with_assistance:
        items = sorted(r.assistance, key=lambda a: a.id)  # oldest first
        data["assistance"] = [assistance_dict(a) for a in items]
    return data


def campaign_dict(c, raised, donors):
    goal = money(c.goal_amount)
    pct = round(min(100.0, raised / goal * 100), 1) if goal > 0 else 0.0
    return {"id": c.id, "title": c.title, "description": c.description or "",
            "goal_amount": goal, "raised": round(raised, 2), "percent": pct, "donors": donors,
            "status": c.status, "village_id": c.village_id,
            "village": c.village.name if c.village else None,
            "created_by": c.creator.full_name if c.creator else "Admin",
            "created_at": iso(c.created_at)}
