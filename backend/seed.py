"""Create the database tables and a first Admin account.

Usage (from the backend/ folder):  python seed.py
"""
from app import create_app, db
from app.models import User, Village

app = create_app()

with app.app_context():
    db.create_all()

    if not User.query.filter_by(email="admin@safenet.np").first():
        admin = User(full_name="System Admin", email="admin@safenet.np", role="admin")
        admin.set_password("Admin1234")
        db.session.add(admin)

    if Village.query.count() == 0:
        db.session.add_all([
            Village(name="Rasuwa", district="Rasuwa", latitude=28.1333, longitude=85.3667),
            Village(name="Nuwakot", district="Nuwakot", latitude=27.9167, longitude=85.1667),
            Village(name="Chitwan", district="Chitwan", latitude=27.5291, longitude=84.3542),
        ])

    db.session.commit()
    print("Database ready. Admin login: admin@safenet.np / Admin1234 (change it after first login!)")
