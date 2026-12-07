import os
import unittest

from app import create_app, db
from app.models import (User, Village, PasswordResetToken, ReliefReport, ReliefAssistance,
                        Alert, Notification, Campaign, Donation, ChatMessage)
from config import Config


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False  # CSRF has its own test class below
    SECRET_KEY = "test-secret"
    OPENWEATHER_API_KEY = ""  # tests must never call the real weather service


class CsrfTestConfig(TestConfig):
    WTF_CSRF_ENABLED = True


class ApiTestCase(unittest.TestCase):
    config = TestConfig

    def setUp(self):
        self.app = create_app(self.config)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        admin = User(full_name="System Admin", email="admin@safenet.np", role="admin")
        admin.set_password("Admin1234")
        db.session.add(admin)
        db.session.add(Village(name="Rasuwa", district="Rasuwa", latitude=28.1, longitude=85.3))
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    # --- helpers ---
    def register(self, **overrides):
        data = {"full_name": "Ram Sharma", "email": "ram@example.com", "village_id": 1,
                "password": "Secret123", "confirm": "Secret123"}
        data.update(overrides)
        return self.client.post("/api/auth/register", json=data)

    def login(self, email, password):
        return self.client.post("/api/auth/login", json={"email": email, "password": password})


class RegistrationTests(ApiTestCase):
    def test_register_creates_reporter(self):
        r = self.register()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(User.query.filter_by(email="ram@example.com").one().role, "reporter")

    def test_cannot_register_as_admin(self):
        self.register(role="admin")  # extra field must be ignored
        self.assertEqual(User.query.filter_by(email="ram@example.com").one().role, "reporter")

    def test_weak_passwords_rejected(self):
        r = self.register(password="abcdefgh", confirm="abcdefgh")
        self.assertEqual(r.status_code, 422)
        self.assertIn("at least one letter and one number", r.get_json()["errors"]["password"])
        r = self.register(password="a1", confirm="a1")
        self.assertIn("between 8 and 128", r.get_json()["errors"]["password"])

    def test_password_mismatch_and_missing_village(self):
        r = self.register(confirm="Different123", village_id=0)
        errors = r.get_json()["errors"]
        self.assertIn("Passwords must match", errors["confirm"])
        self.assertIn("Please choose your village", errors["village_id"])

    def test_duplicate_email_rejected(self):
        self.register()
        r = self.register()
        self.assertEqual(r.status_code, 422)
        self.assertIn("already registered", r.get_json()["errors"]["email"])

    def test_invalid_email_and_garbage_body(self):
        self.assertIn("email", self.register(email="not-an-email").get_json()["errors"])
        r = self.client.post("/api/auth/register", data="not json", content_type="text/plain")
        self.assertEqual(r.status_code, 422)  # treated as an empty body, not a crash

    def test_password_is_hashed(self):
        self.register()
        u = User.query.filter_by(email="ram@example.com").one()
        self.assertNotEqual(u.password_hash, "Secret123")
        self.assertTrue(u.check_password("Secret123"))


class LoginTests(ApiTestCase):
    def test_login_good_and_bad(self):
        self.register()
        bad = self.login("ram@example.com", "WrongPass1")
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.get_json()["error"], "Invalid email or password.")
        good = self.login("ram@example.com", "Secret123")
        self.assertEqual(good.status_code, 200)
        self.assertEqual(good.get_json()["user"]["role"], "reporter")
        self.assertNotIn("password_hash", good.get_json()["user"])
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_unknown_email_gives_same_error(self):
        r = self.login("nobody@example.com", "Whatever123")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.get_json()["error"], "Invalid email or password.")

    def test_deactivated_user_cannot_login(self):
        self.register()
        User.query.filter_by(email="ram@example.com").one().is_active = False
        db.session.commit()
        r = self.login("ram@example.com", "Secret123")
        self.assertEqual(r.status_code, 403)
        self.assertIn("deactivated", r.get_json()["error"])

    def test_logout_requires_post(self):
        self.login("admin@safenet.np", "Admin1234")
        self.client.get("/api/auth/logout")  # GET must NOT log the user out
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_me_requires_login_and_returns_json(self):
        r = self.client.get("/api/auth/me")
        self.assertEqual(r.status_code, 401)
        self.assertIn("log in", r.get_json()["error"])


class RoleTests(ApiTestCase):
    def test_reporter_blocked_from_admin_api(self):
        self.register()
        self.login("ram@example.com", "Secret123")
        r = self.client.get("/api/admin/users")
        self.assertEqual(r.status_code, 403)
        self.assertIn("permission", r.get_json()["error"])

    def test_anonymous_blocked_from_admin_api(self):
        self.assertEqual(self.client.get("/api/admin/users").status_code, 401)

    def test_admin_can_manage_users_but_not_self(self):
        self.register()
        self.login("admin@safenet.np", "Admin1234")
        listing = self.client.get("/api/admin/users").get_json()
        self.assertEqual({u["email"] for u in listing["users"]}, {"admin@safenet.np", "ram@example.com"})

        ram = User.query.filter_by(email="ram@example.com").one()
        r = self.client.post(f"/api/admin/users/{ram.id}/role", json={"role": "admin"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(db.session.get(User, ram.id).role, "admin")

        admin = User.query.filter_by(email="admin@safenet.np").one()
        self.assertEqual(self.client.post(f"/api/admin/users/{admin.id}/role", json={"role": "reporter"}).status_code, 400)
        self.assertEqual(db.session.get(User, admin.id).role, "admin")
        self.assertEqual(self.client.post(f"/api/admin/users/{ram.id}/role", json={"role": "hacker"}).status_code, 400)
        self.assertEqual(self.client.post(f"/api/admin/users/{admin.id}/toggle").status_code, 400)
        self.assertEqual(self.client.post("/api/admin/users/9999/toggle").status_code, 404)

    def test_admin_can_deactivate_user(self):
        self.register()
        self.login("admin@safenet.np", "Admin1234")
        ram = User.query.filter_by(email="ram@example.com").one()
        self.client.post(f"/api/admin/users/{ram.id}/toggle")
        self.assertFalse(db.session.get(User, ram.id).is_active)


class PasswordTests(ApiTestCase):
    def test_change_password(self):
        self.register()
        self.login("ram@example.com", "Secret123")
        bad = self.client.post("/api/auth/change-password",
                               json={"current_password": "nope", "new_password": "NewSecret1", "confirm": "NewSecret1"})
        self.assertEqual(bad.status_code, 422)
        self.assertIn("Current password is incorrect", bad.get_json()["errors"]["current_password"])
        ok = self.client.post("/api/auth/change-password",
                              json={"current_password": "Secret123", "new_password": "NewSecret1", "confirm": "NewSecret1"})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(User.query.filter_by(email="ram@example.com").one().check_password("NewSecret1"))

    def test_change_password_requires_login(self):
        r = self.client.post("/api/auth/change-password", json={})
        self.assertEqual(r.status_code, 401)

    def test_reset_flow_token_single_use(self):
        self.register()
        user = User.query.filter_by(email="ram@example.com").one()
        raw = PasswordResetToken.issue(user)
        self.assertNotEqual(PasswordResetToken.query.one().token_hash, raw)  # only the hash is stored
        self.assertEqual(self.client.get(f"/api/auth/reset-password/{raw}").status_code, 200)
        r = self.client.post(f"/api/auth/reset-password/{raw}", json={"password": "Brand1New", "confirm": "Brand1New"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(db.session.get(User, user.id).check_password("Brand1New"))
        again = self.client.get(f"/api/auth/reset-password/{raw}")
        self.assertEqual(again.status_code, 404)
        self.assertIn("invalid or has expired", again.get_json()["error"])
        reuse = self.client.post(f"/api/auth/reset-password/{raw}", json={"password": "Another1Pass", "confirm": "Another1Pass"})
        self.assertEqual(reuse.status_code, 404)

    def test_reset_rejects_weak_password_without_using_token(self):
        self.register()
        user = User.query.filter_by(email="ram@example.com").one()
        raw = PasswordResetToken.issue(user)
        r = self.client.post(f"/api/auth/reset-password/{raw}", json={"password": "short", "confirm": "short"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.client.get(f"/api/auth/reset-password/{raw}").status_code, 200)

    def test_forgot_password_does_not_reveal_accounts(self):
        a = self.client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
        self.register()
        b = self.client.post("/api/auth/forgot-password", json={"email": "ram@example.com"})
        self.assertEqual(a.status_code, 200)
        self.assertEqual(a.get_json(), b.get_json())
        self.assertIn("If that email is registered", a.get_json()["message"])
        self.assertNotIn("dev_reset_link", b.get_json())  # only exposed in debug mode


class PublicApiAndFrontendTests(ApiTestCase):
    def test_villages_list_is_public(self):
        r = self.client.get("/api/villages")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["villages"][0]["name"], "Rasuwa")

    def test_unknown_api_path_returns_json_404(self):
        r = self.client.get("/api/does-not-exist")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"], "Not found.")

    def test_frontend_files_are_served(self):
        for path, marker in [("/", b"Log in"), ("/register.html", b"Create an account"),
                             ("/css/style.css", b"body{"), ("/js/api.js", b"Api")]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(marker, r.data, path)

    def test_login_page_images_are_served(self):
        html = self.client.get("/").data.decode()
        for name in ("rescue-helicopter.jpg", "flooded-street.jpg", "border-landslide.jpg"):
            self.assertIn("images/" + name, html)
            r = self.client.get("/images/" + name)
            self.assertEqual(r.status_code, 200, name)
            self.assertEqual(r.mimetype, "image/jpeg", name)

    def test_backend_files_are_not_served(self):
        for path in ("/config.py", "/safenet.db", "/.env", "/app/models.py"):
            self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_backend_has_no_templates(self):
        self.assertFalse(os.path.isdir(os.path.join(self.app.root_path, "templates")))

    def test_security_headers(self):
        r = self.client.get("/api/villages")
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.assertEqual(r.headers["Cache-Control"], "no-store")


class CsrfTests(ApiTestCase):
    config = CsrfTestConfig

    def test_post_without_token_is_rejected(self):
        r = self.login("admin@safenet.np", "Admin1234")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Security token", r.get_json()["error"])

    def test_post_with_token_is_accepted(self):
        token = self.client.get("/api/csrf").get_json()["csrf_token"]
        r = self.client.post("/api/auth/login", json={"email": "admin@safenet.np", "password": "Admin1234"},
                             headers={"X-CSRFToken": token})
        self.assertEqual(r.status_code, 200)

    def test_wrong_token_is_rejected(self):
        self.client.get("/api/csrf")
        r = self.client.post("/api/auth/login", json={"email": "admin@safenet.np", "password": "Admin1234"},
                             headers={"X-CSRFToken": "forged"})
        self.assertEqual(r.status_code, 400)


class FeatureTableTests(ApiTestCase):
    """Alerts, assistance, donations and chat tables (built ahead of their screens)."""

    def test_new_feature_tables_and_relationships(self):
        admin = User.query.filter_by(email="admin@safenet.np").one()
        village = Village.query.first()
        report = ReliefReport(user_id=admin.id, village_id=village.id, need_type="food",
                              description="Need rice", urgency="high")
        db.session.add(report); db.session.commit()
        db.session.add(ReliefAssistance(report_id=report.id, admin_id=admin.id, assistance_type="food packs"))
        alert = Alert(village_id=village.id, level="warning", message="Heavy rain upstream")
        db.session.add(alert); db.session.commit()
        db.session.add(Notification(alert_id=alert.id, user_id=admin.id))
        camp = Campaign(created_by=admin.id, village_id=village.id, title="Rasuwa relief", goal_amount=50000)
        db.session.add(camp); db.session.commit()
        db.session.add(Donation(campaign_id=camp.id, user_id=admin.id, amount=500))
        db.session.add(ChatMessage(user_id=admin.id, sender="user", message="What should I do in a flood?"))
        db.session.commit()
        self.assertEqual(len(report.assistance), 1)
        self.assertEqual(len(alert.notifications), 1)
        self.assertEqual(len(camp.donations), 1)
        self.assertEqual(len(admin.chat_messages), 1)
        self.assertEqual(report.assistance[0].status, "planned")
        self.assertEqual(alert.source, "auto")


class VillageAdminTests(ApiTestCase):
    GOOD = {"name": "Dhunche", "district": "Rasuwa", "latitude": "28.1", "longitude": "85.3"}

    def as_admin(self):
        self.login("admin@safenet.np", "Admin1234")

    def test_reporter_cannot_manage_villages(self):
        self.register()
        self.login("ram@example.com", "Secret123")
        self.assertEqual(self.client.get("/api/admin/villages").status_code, 403)
        self.assertEqual(self.client.post("/api/admin/villages", json=self.GOOD).status_code, 403)

    def test_add_edit_delete_village(self):
        self.as_admin()
        r = self.client.post("/api/admin/villages", json=self.GOOD)
        self.assertEqual(r.status_code, 201)
        vid = r.get_json()["village"]["id"]
        self.assertEqual(Village.query.filter_by(name="Dhunche").one().latitude, 28.1)

        r = self.client.post(f"/api/admin/villages/{vid}", json={**self.GOOD, "name": "Dhunche Bazaar"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(db.session.get(Village, vid).name, "Dhunche Bazaar")

        self.assertEqual(self.client.post(f"/api/admin/villages/{vid}/delete").status_code, 200)
        self.assertIsNone(db.session.get(Village, vid))

    def test_validation(self):
        self.as_admin()
        r = self.client.post("/api/admin/villages", json={"name": "A", "district": "", "latitude": "abc", "longitude": "10"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(set(r.get_json()["errors"]), {"name", "district", "latitude", "longitude"})
        swapped = self.client.post("/api/admin/villages", json={**self.GOOD, "latitude": "85.3", "longitude": "28.1"})
        self.assertEqual(swapped.status_code, 422)

    def test_duplicate_village_rejected(self):
        self.as_admin()
        dup = self.client.post("/api/admin/villages", json={**self.GOOD, "name": "rasuwa"})
        self.assertEqual(dup.status_code, 422)
        self.assertIn("already exists", dup.get_json()["errors"]["name"])

    def test_cannot_delete_village_in_use(self):
        self.register()  # Ram signs up in village 1
        self.as_admin()
        r = self.client.post("/api/admin/villages/1/delete")
        self.assertEqual(r.status_code, 409)
        self.assertIsNotNone(db.session.get(Village, 1))

    def test_new_village_appears_on_register_page_list(self):
        self.as_admin()
        self.client.post("/api/admin/villages", json=self.GOOD)
        names = [v["name"] for v in self.client.get("/api/villages").get_json()["villages"]]
        self.assertIn("Dhunche", names)


if __name__ == "__main__":
    unittest.main()
