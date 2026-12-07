"""OPTIONAL: fill the database with sample data so the dashboard, charts and map have something to show.

Usage (from the backend/ folder, after python seed.py):  python seed_demo.py
Creates a demo reporter (demo@safenet.np / Demo1234), sample relief reports, rainfall history,
one flood alert and one fundraising campaign (test mode). Safe to run once; delete safenet.db to reset.
"""
import random
from datetime import datetime, timedelta
from decimal import Decimal

from app import create_app, db
from app.models import (Alert, Campaign, Donation, RainfallReading, ReliefAssistance, ReliefReport,
                        User, Village)
from app.flood import create_alert, risk_from_rainfall

random.seed(7)
app = create_app()

with app.app_context():
    villages = Village.query.order_by(Village.id).all()
    admin = User.query.filter_by(email="admin@safenet.np").first()
    if not villages or not admin:
        raise SystemExit("Run  python seed.py  first.")
    if User.query.filter_by(email="demo@safenet.np").first():
        raise SystemExit("Demo data already exists. Delete safenet.db and run seed.py again to reset.")

    demo = User(full_name="Demo Reporter", email="demo@safenet.np", role="reporter", village_id=villages[0].id)
    demo.set_password("Demo1234")
    db.session.add(demo)
    db.session.flush()

    # 24 hours of rainfall readings per village; the first village ends in a heavy-rain spike
    now = datetime.utcnow()
    for index, village in enumerate(villages):
        for hour in range(24, 0, -1):
            base = random.uniform(0, 12)
            mm = base + (60 if index == 0 and hour <= 3 else 0)
            db.session.add(RainfallReading(village_id=village.id, rainfall_mm=round(mm, 1),
                                           risk_level=risk_from_rainfall(mm),
                                           recorded_at=now - timedelta(hours=hour)))
        last = 70.0 if index == 0 else round(random.uniform(5, 40), 1)
        village.current_risk = risk_from_rainfall(last)
        village.last_checked = now
        db.session.add(RainfallReading(village_id=village.id, rainfall_mm=last,
                                       risk_level=village.current_risk, recorded_at=now))

    # sample relief reports over the last two weeks
    needs = ["food", "shelter", "medical", "missing_person", "other"]
    texts = {"food": "Families have lost their stored grain and need rice and lentils.",
             "shelter": "Several houses damaged; people need tarpaulins and a safe place to sleep.",
             "medical": "Injured villagers and a pregnant woman need a medical team.",
             "missing_person": "A child has not been seen since the river rose last night.",
             "other": "The footbridge is washed away and the village is cut off."}
    for i in range(14):
        need = random.choice(needs)
        created = now - timedelta(days=random.randint(0, 13), hours=random.randint(0, 20))
        resolved = random.random() < 0.4
        report = ReliefReport(user_id=demo.id, village_id=random.choice(villages).id, need_type=need,
                              description=texts[need], urgency=random.choice(["low", "medium", "high"]),
                              status="resolved" if resolved else "pending", created_at=created,
                              resolved_at=created + timedelta(days=1) if resolved else None)
        db.session.add(report)
        db.session.flush()
        if resolved:
            db.session.add(ReliefAssistance(report_id=report.id, admin_id=admin.id,
                                            assistance_type="Relief supplies", status="delivered",
                                            notes="Delivered by the ward team.", created_at=created))

    create_alert(villages[0], "danger",
                 f"High flood risk in {villages[0].name}: heavy rain expected. Move to higher ground if water rises.",
                 created_by=None, source="auto")

    campaign = Campaign(created_by=admin.id, village_id=villages[0].id, title=f"{villages[0].name} flood relief",
                        description="Food, tarpaulins and medicine for families affected by the floods. TEST MODE.",
                        goal_amount=Decimal("50000"))
    db.session.add(campaign)
    db.session.flush()
    for amount in (500, 1000, 2500):
        db.session.add(Donation(campaign_id=campaign.id, user_id=demo.id, amount=Decimal(amount),
                                payment_method="test", status="completed", transaction_ref=f"TEST-DEMO{amount}"))

    db.session.commit()
    print("Demo data added. Log in as demo@safenet.np / Demo1234 (reporter) or admin@safenet.np / Admin1234.")
