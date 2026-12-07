import secrets
from decimal import Decimal

from flask import Blueprint, jsonify, abort
from flask_login import current_user, login_required
from sqlalchemy import func

from app import db
from app.decorators import admin_required
from app.models import Campaign, Donation, Village
from app.serializers import campaign_dict, iso, money
from app.validators import json_body, text, to_float, to_int

campaigns_bp = Blueprint("campaigns", __name__)

MIN_DONATION, MAX_DONATION = 10, 100000  # NPR, test mode


def _amount(value, low, high):
    number = to_float(value)
    if number is None or not low <= number <= high:
        return None
    return Decimal(str(round(number, 2)))


def _totals(campaign):
    total, donors = (db.session.query(func.coalesce(func.sum(Donation.amount), 0), func.count(Donation.id))
                     .filter(Donation.campaign_id == campaign.id, Donation.status == "completed").one())
    return money(total), int(donors)


def _campaign_json(c):
    raised, donors = _totals(c)
    return campaign_dict(c, raised, donors)


@campaigns_bp.route("")
@login_required
def list_campaigns():
    rows = Campaign.query.order_by(Campaign.status.asc(), Campaign.created_at.desc(), Campaign.id.desc()).all()
    return jsonify(campaigns=[_campaign_json(c) for c in rows],
                   min_donation=MIN_DONATION, max_donation=MAX_DONATION)


@campaigns_bp.route("", methods=["POST"])
@admin_required
def create_campaign():
    data = json_body()
    errors = {}
    title = text(data, "title").strip()
    description = text(data, "description").strip()
    goal = _amount(data.get("goal_amount"), 100, 10000000)
    village_id = to_int(data.get("village_id")) or None

    if not 3 <= len(title) <= 150:
        errors["title"] = "Title must be between 3 and 150 characters."
    if len(description) > 2000:
        errors["description"] = "Description can be at most 2000 characters."
    if goal is None:
        errors["goal_amount"] = "Goal must be a number between 100 and 10,000,000."
    if village_id and not db.session.get(Village, village_id):
        errors["village_id"] = "Choose a valid village or leave it empty."
    if errors:
        return jsonify(error="Please fix the highlighted fields.", errors=errors), 422

    campaign = Campaign(created_by=current_user.id, village_id=village_id, title=title,
                        description=description or None, goal_amount=goal)
    db.session.add(campaign)
    db.session.commit()
    return jsonify(message="Campaign created.", campaign=_campaign_json(campaign)), 201


@campaigns_bp.route("/<int:campaign_id>")
@login_required
def get_campaign(campaign_id):
    campaign = db.session.get(Campaign, campaign_id) or abort(404)
    recent = (Donation.query.filter_by(campaign_id=campaign.id, status="completed")
              .order_by(Donation.created_at.desc(), Donation.id.desc()).limit(10).all())
    return jsonify(
        campaign=_campaign_json(campaign),
        donations=[{"donor": d.donor.full_name.split()[0], "amount": money(d.amount),
                    "created_at": iso(d.created_at)} for d in recent],  # first names only
        min_donation=MIN_DONATION, max_donation=MAX_DONATION)


@campaigns_bp.route("/<int:campaign_id>/toggle", methods=["POST"])
@admin_required
def toggle_campaign(campaign_id):
    campaign = db.session.get(Campaign, campaign_id) or abort(404)
    campaign.status = "closed" if campaign.status == "active" else "active"
    db.session.commit()
    return jsonify(message=f"Campaign {campaign.status}.", campaign=_campaign_json(campaign))


@campaigns_bp.route("/<int:campaign_id>/donate", methods=["POST"])
@login_required
def donate(campaign_id):
    """TEST MODE: records a donation but moves no real money and stores no payment details.
    To go live, replace this body with an eSewa / Khalti payment flow and confirm with their servers."""
    campaign = db.session.get(Campaign, campaign_id) or abort(404)
    if campaign.status != "active":
        return jsonify(error="This campaign is closed."), 409
    amount = _amount(json_body().get("amount"), MIN_DONATION, MAX_DONATION)
    if amount is None:
        return jsonify(error=f"Enter an amount between {MIN_DONATION:,} and {MAX_DONATION:,}.",
                       errors={"amount": f"Between {MIN_DONATION:,} and {MAX_DONATION:,}."}), 422
    donation = Donation(campaign_id=campaign.id, user_id=current_user.id, amount=amount,
                        payment_method="test", status="completed",
                        transaction_ref="TEST-" + secrets.token_hex(6).upper())
    db.session.add(donation)
    db.session.commit()
    return jsonify(message=f"Test donation of NPR {float(amount):,.2f} recorded. No real money was charged.",
                   transaction_ref=donation.transaction_ref, campaign=_campaign_json(campaign)), 201
