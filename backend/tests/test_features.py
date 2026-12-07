import json
import os
import re
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from app import db
from app.models import Alert, Notification, ReliefReport, User, Village
from app.flood import record_reading, risk_from_rainfall
from app.weather import WeatherError, fetch_rainfall
from tests.test_auth import ApiTestCase


class FeatureCase(ApiTestCase):
    """Base class: village 1 (Rasuwa) and an admin already exist; adds helpers."""

    def setUp(self):
        super().setUp()
        db.session.add(Village(name="Nuwakot", district="Nuwakot", latitude=27.9, longitude=85.1))
        db.session.commit()

    def make_user(self, email, village_id=1, name="Test User", role="reporter"):
        user = User(full_name=name, email=email, village_id=village_id, role=role)
        user.set_password("Secret123")
        db.session.add(user)
        db.session.commit()
        return user

    def login_as(self, email):
        r = self.login(email, "Secret123" if email != "admin@safenet.np" else "Admin1234")
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))

    def as_admin(self):
        self.login_as("admin@safenet.np")

    def as_reporter(self, email="ram@example.com", village_id=1, name="Ram Sharma"):
        user = self.make_user(email, village_id, name)
        self.login_as(email)
        return user

    def new_report(self, **overrides):
        data = {"need_type": "food", "urgency": "high", "description": "We need rice and lentils.", "village_id": 1}
        data.update(overrides)
        return self.client.post("/api/reports", json=data)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


# ------------------------------------------------------------------ weather and risk

class RiskTests(FeatureCase):
    def test_thresholds(self):
        self.assertEqual(risk_from_rainfall(5), "low")
        self.assertEqual(risk_from_rainfall(35), "medium")
        self.assertEqual(risk_from_rainfall(80), "high")
        self.assertEqual(risk_from_rainfall(0, rain_1h=10), "medium")
        self.assertEqual(risk_from_rainfall(0, rain_1h=25), "high")

    def test_weather_parsing(self):
        def fake(request, timeout=0):
            if "/forecast" in request.full_url:
                return FakeResponse({"list": [{"rain": {"3h": 10}}, {"rain": {"3h": 5}}, {}]})
            return FakeResponse({"rain": {"1h": 2.5}})
        with patch("app.weather.urlopen", side_effect=fake):
            data = fetch_rainfall(28.1, 85.3, "abc")
        self.assertEqual(data, {"rain_1h": 2.5, "rain_24h": 15.0})

    def test_weather_missing_key_and_bad_key(self):
        with self.assertRaises(WeatherError) as ctx:
            fetch_rainfall(1, 2, "")
        self.assertTrue(ctx.exception.fatal)
        error = HTTPError("http://x", 401, "Unauthorized", {}, None)
        with patch("app.weather.urlopen", side_effect=error):
            with self.assertRaises(WeatherError) as ctx:
                fetch_rainfall(1, 2, "badkey")
        self.assertIn("rejected the API key", str(ctx.exception))
        self.assertNotIn("badkey", str(ctx.exception))

    def test_high_risk_creates_one_alert_and_notifications(self):
        self.make_user("ram@example.com", village_id=1)
        self.make_user("sita@example.com", village_id=2)  # other village: must not be notified
        village = db.session.get(Village, 1)

        result = record_reading(village, 80)
        self.assertEqual(result["risk"], "high")
        self.assertIsNotNone(result["alert"])
        self.assertEqual(Alert.query.count(), 1)
        recipients = {n.user_id for n in Notification.query.all()}
        self.assertEqual(recipients, {User.query.filter_by(email="ram@example.com").one().id,
                                      User.query.filter_by(email="admin@safenet.np").one().id})

        self.assertIsNone(record_reading(village, 90)["alert"])  # still high: no second alert
        self.assertEqual(Alert.query.count(), 1)

        record_reading(village, 5)  # danger passed
        self.assertEqual(village.current_risk, "low")
        self.assertFalse(Alert.query.one().is_active)

    def test_manual_reading_route(self):
        self.as_reporter()
        self.assertEqual(self.client.post("/api/risk/villages/1/manual", json={"rainfall_mm": 80}).status_code, 403)
        self.client.post("/api/auth/logout")
        self.as_admin()
        bad = self.client.post("/api/risk/villages/1/manual", json={"rainfall_mm": "lots"})
        self.assertEqual(bad.status_code, 422)
        ok = self.client.post("/api/risk/villages/1/manual", json={"rainfall_mm": 80})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["risk"], "high")
        self.assertTrue(ok.get_json()["alert_sent"])
        self.assertEqual(db.session.get(Village, 1).current_risk, "high")

    def test_check_routes_without_api_key(self):
        self.as_admin()
        one = self.client.post("/api/risk/villages/1/check")
        self.assertEqual(one.status_code, 502)
        self.assertIn("API key", one.get_json()["error"])
        everyone = self.client.post("/api/risk/check-all")
        self.assertEqual(everyone.status_code, 502)
        self.assertEqual(len(everyone.get_json()["failures"]), 1)  # stopped after the first fatal error

    def test_check_route_with_mocked_weather(self):
        self.app.config["OPENWEATHER_API_KEY"] = "test-key"
        self.as_admin()
        with patch("app.flood.fetch_rainfall", return_value={"rain_1h": 0.0, "rain_24h": 75.0}):
            r = self.client.post("/api/risk/villages/1/check")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.get_json()["risk"], "high")
            all_r = self.client.post("/api/risk/check-all")
        self.assertEqual(all_r.status_code, 200)
        self.assertEqual(all_r.get_json()["checked"], 2)

    def test_map_and_readings_are_public(self):
        self.as_admin()
        self.client.post("/api/risk/villages/1/manual", json={"rainfall_mm": 10})
        self.client.post("/api/risk/villages/1/manual", json={"rainfall_mm": 40})
        self.client.post("/api/auth/logout")
        data = self.client.get("/api/risk/map").get_json()
        rasuwa = next(v for v in data["villages"] if v["name"] == "Rasuwa")
        self.assertEqual(rasuwa["rainfall_mm"], 40)
        self.assertEqual(rasuwa["current_risk"], "medium")
        self.assertEqual(data["summary"]["medium"], 1)
        readings = self.client.get("/api/risk/villages/1/readings").get_json()["readings"]
        self.assertEqual([r["rainfall_mm"] for r in readings], [10, 40])  # oldest first
        self.assertTrue(readings[0]["recorded_at"].endswith("Z"))


# ------------------------------------------------------------------ relief reports

class ReportTests(FeatureCase):
    def test_create_defaults_to_own_village_and_validates(self):
        self.as_reporter(village_id=2)
        r = self.new_report(village_id=None)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["report"]["village"], "Nuwakot")
        bad = self.client.post("/api/reports", json={"need_type": "pizza", "urgency": "", "description": "x"})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(set(bad.get_json()["errors"]), {"need_type", "urgency", "description"})

    def test_privacy_between_reporters(self):
        self.as_reporter("ram@example.com")
        rid = self.new_report().get_json()["report"]["id"]
        self.client.post("/api/auth/logout")
        self.as_reporter("sita@example.com", name="Sita Rai")
        self.assertEqual(self.client.get(f"/api/reports/{rid}").status_code, 404)
        self.assertEqual(self.client.get("/api/reports").get_json()["total"], 0)
        self.assertEqual(self.client.post(f"/api/reports/{rid}/delete").status_code, 404)
        self.client.post("/api/auth/logout")
        self.as_admin()
        self.assertEqual(self.client.get(f"/api/reports/{rid}").status_code, 200)
        self.assertEqual(self.client.get("/api/reports").get_json()["total"], 1)

    def test_edit_and_delete_rules(self):
        self.as_reporter()
        rid = self.new_report().get_json()["report"]["id"]
        ok = self.client.post(f"/api/reports/{rid}", json={"need_type": "shelter", "urgency": "low",
                                                           "description": "Roof damaged badly.", "village_id": 1})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(db.session.get(ReliefReport, rid).need_type, "shelter")
        self.assertEqual(self.client.post(f"/api/reports/{rid}/status", json={"status": "resolved"}).status_code, 403)

        self.client.post("/api/auth/logout")
        self.as_admin()
        done = self.client.post(f"/api/reports/{rid}/status", json={"status": "resolved"})
        self.assertEqual(done.status_code, 200)
        self.assertIsNotNone(db.session.get(ReliefReport, rid).resolved_at)
        self.assertEqual(self.client.post(f"/api/reports/{rid}/status", json={"status": "nope"}).status_code, 400)

        self.client.post("/api/auth/logout")
        self.login_as("ram@example.com")
        self.assertEqual(self.client.post(f"/api/reports/{rid}", json={"need_type": "food", "urgency": "low",
                                                                      "description": "Changed my mind."}).status_code, 403)
        self.assertEqual(self.client.post(f"/api/reports/{rid}/delete").status_code, 403)

    def test_owner_can_delete_pending(self):
        self.as_reporter()
        rid = self.new_report().get_json()["report"]["id"]
        self.assertEqual(self.client.post(f"/api/reports/{rid}/delete").status_code, 200)
        self.assertIsNone(db.session.get(ReliefReport, rid))

    def test_search_filters_sort_and_paging(self):
        self.as_reporter()
        self.new_report(need_type="food", urgency="low", description="Need rice for 20 families")
        self.new_report(need_type="medical", urgency="high", description="Doctor needed urgently")
        self.new_report(need_type="shelter", urgency="medium", description="100% of roofs destroyed", village_id=2)
        self.client.post("/api/auth/logout")
        self.as_admin()
        get = lambda qs: self.client.get("/api/reports?" + qs).get_json()

        self.assertEqual(get("")["total"], 3)
        self.assertEqual(get("need_type=medical")["total"], 1)
        self.assertEqual(get("urgency=low")["reports"][0]["need_type"], "food")
        self.assertEqual(get("village_id=2")["total"], 1)
        self.assertEqual(get("q=rice")["total"], 1)
        self.assertEqual(get("q=Ram")["total"], 3)          # matches the reporter's name
        self.assertEqual(get("q=Nuwakot")["total"], 1)       # matches the village name
        self.assertEqual(get("q=100%25")["total"], 1)        # % is searched literally
        self.assertEqual(get("q=%25")["total"], 1)
        self.assertEqual(get("status=resolved")["total"], 0)
        self.assertEqual(get("sort=urgent")["reports"][0]["urgency"], "high")
        self.assertEqual(get("sort=old")["reports"][0]["need_type"], "food")

        page = get("per_page=2&page=2")
        self.assertEqual((page["total"], page["pages"], len(page["reports"])), (3, 2, 1))

    def test_assistance_tracking(self):
        self.as_reporter()
        rid = self.new_report().get_json()["report"]["id"]
        self.assertEqual(self.client.post(f"/api/reports/{rid}/assistance",
                                          json={"assistance_type": "Food packs"}).status_code, 403)
        self.client.post("/api/auth/logout")
        self.as_admin()
        bad = self.client.post(f"/api/reports/{rid}/assistance", json={"assistance_type": "x"})
        self.assertEqual(bad.status_code, 422)
        added = self.client.post(f"/api/reports/{rid}/assistance",
                                 json={"assistance_type": "Food packs", "notes": "20 kg rice", "status": "in_progress"})
        self.assertEqual(added.status_code, 201)
        aid = added.get_json()["assistance"]["id"]
        upd = self.client.post(f"/api/reports/{rid}/assistance/{aid}", json={"status": "delivered"})
        self.assertEqual(upd.get_json()["assistance"]["status"], "delivered")
        self.assertEqual(self.client.post(f"/api/reports/{rid}/assistance/{aid}", json={"status": "??"}).status_code, 400)
        self.assertEqual(self.client.post(f"/api/reports/999/assistance/{aid}", json={}).status_code, 404)

        self.client.post("/api/auth/logout")
        self.login_as("ram@example.com")
        detail = self.client.get(f"/api/reports/{rid}").get_json()["report"]
        self.assertEqual(detail["assistance"][0]["assistance_type"], "Food packs")
        self.assertEqual(detail["assistance"][0]["status"], "delivered")

    def test_reports_require_login(self):
        self.assertEqual(self.client.get("/api/reports").status_code, 401)
        self.assertEqual(self.client.post("/api/reports", json={}).status_code, 401)


# ------------------------------------------------------------------ alerts and notifications

class AlertTests(FeatureCase):
    def test_manual_alert_notifies_only_that_village(self):
        ram = self.make_user("ram@example.com", village_id=1)
        sita = self.make_user("sita@example.com", village_id=2)
        self.as_admin()
        self.assertEqual(self.client.post("/api/alerts", json={"village_id": 1, "level": "nope", "message": "x"}).status_code, 422)
        r = self.client.post("/api/alerts", json={"village_id": 1, "level": "warning", "message": "River is rising fast"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual({n.user_id for n in Notification.query.all()},
                         {ram.id, User.query.filter_by(email="admin@safenet.np").one().id})
        self.assertEqual(Notification.query.filter_by(user_id=sita.id).count(), 0)

    def test_reporters_cannot_send_and_only_see_own_village(self):
        self.as_admin()
        self.client.post("/api/alerts", json={"village_id": 1, "level": "watch", "message": "Heavy rain tonight"})
        self.client.post("/api/alerts", json={"village_id": 2, "level": "danger", "message": "Evacuate the river bank"})
        self.client.post("/api/auth/logout")
        self.as_reporter(village_id=1)
        self.assertEqual(self.client.post("/api/alerts", json={}).status_code, 403)
        alerts = self.client.get("/api/alerts").get_json()["alerts"]
        self.assertEqual([a["village"] for a in alerts], ["Rasuwa"])

    def test_deactivate_alert(self):
        self.as_admin()
        aid = self.client.post("/api/alerts", json={"village_id": 1, "level": "watch",
                                                    "message": "Heavy rain tonight"}).get_json()["alert"]["id"]
        self.assertEqual(self.client.post(f"/api/alerts/{aid}/deactivate").status_code, 200)
        self.assertFalse(db.session.get(Alert, aid).is_active)

    def test_notifications_read_flow(self):
        self.make_user("ram@example.com", village_id=1)
        self.as_admin()
        for text in ("Heavy rain tonight", "River is rising fast"):
            self.client.post("/api/alerts", json={"village_id": 1, "level": "watch", "message": text})
        self.assertEqual(self.client.get("/api/notifications/unread-count").get_json()["count"], 2)
        items = self.client.get("/api/notifications").get_json()["notifications"]
        self.assertEqual(len(items), 2)
        self.assertEqual(self.client.post(f"/api/notifications/{items[0]['id']}/read").status_code, 200)
        self.assertEqual(self.client.get("/api/notifications/unread-count").get_json()["count"], 1)
        self.client.post("/api/notifications/read-all")
        self.assertEqual(self.client.get("/api/notifications/unread-count").get_json()["count"], 0)

    def test_cannot_read_someone_elses_notification(self):
        self.make_user("ram@example.com", village_id=1)
        self.as_admin()
        self.client.post("/api/alerts", json={"village_id": 1, "level": "watch", "message": "Heavy rain tonight"})
        ram_note = Notification.query.filter(Notification.user_id != User.query.filter_by(
            email="admin@safenet.np").one().id).one()
        self.assertEqual(self.client.post(f"/api/notifications/{ram_note.id}/read").status_code, 404)
        self.assertFalse(db.session.get(Notification, ram_note.id).is_read)


# ------------------------------------------------------------------ dashboard

class DashboardTests(FeatureCase):
    def test_admin_dashboard(self):
        self.as_reporter()
        self.new_report(need_type="food")
        self.new_report(need_type="medical")
        self.client.post("/api/auth/logout")
        self.as_admin()
        self.client.post("/api/risk/villages/1/manual", json={"rainfall_mm": 90})
        d = self.client.get("/api/dashboard").get_json()
        self.assertEqual(d["role"], "admin")
        self.assertEqual(d["stats"]["pending"], 2)
        self.assertEqual(d["stats"]["villages"], 2)
        self.assertEqual(d["stats"]["active_alerts"], 1)
        self.assertEqual(d["by_need"]["food"], 1)
        self.assertEqual(d["by_need"]["shelter"], 0)
        self.assertEqual(d["risk"], {"low": 1, "medium": 0, "high": 1})
        self.assertEqual(len(d["per_day"]["labels"]), 14)
        self.assertEqual(sum(d["per_day"]["values"]), 2)
        self.assertEqual([v["name"] for v in d["at_risk"]], ["Rasuwa"])

    def test_reporter_dashboard_is_only_their_data(self):
        self.as_reporter()
        self.new_report()
        d = self.client.get("/api/dashboard").get_json()
        self.assertEqual(d["role"], "reporter")
        self.assertEqual(d["my_reports"]["pending"], 1)
        self.assertEqual(d["village"]["name"], "Rasuwa")
        self.assertNotIn("stats", d)

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get("/api/dashboard").status_code, 401)


# ------------------------------------------------------------------ chatbot

class ChatTests(FeatureCase):
    def ask(self, text):
        r = self.client.post("/api/chat", json={"message": text})
        self.assertEqual(r.status_code, 200)
        return r.get_json()["messages"][1]["message"]

    def test_answers(self):
        self.as_reporter()
        self.assertIn("higher ground", self.ask("What should I do during a flood?"))
        self.assertIn("New report", self.ask("How do I submit a report?"))
        self.assertIn("boil", self.ask("Is the water safe to drink after a flood?"))
        self.assertIn("emergency bag", self.ask("How do I prepare for a flood?").lower())
        self.assertIn("102", self.ask("What are the emergency numbers?"))
        self.assertIn("didn't understand", self.ask("zzz qqq"))
        risk = self.ask("What is the flood risk in my village?")
        self.assertIn("Rasuwa", risk)
        self.assertIn("LOW", risk)

    def test_history_and_clear_are_private(self):
        self.as_reporter("ram@example.com")
        self.ask("hello")
        self.assertEqual(len(self.client.get("/api/chat").get_json()["messages"]), 2)
        self.client.post("/api/auth/logout")
        self.as_reporter("sita@example.com", name="Sita Rai")
        self.assertEqual(self.client.get("/api/chat").get_json()["messages"], [])
        self.client.post("/api/auth/logout")
        self.login_as("ram@example.com")
        self.client.post("/api/chat/clear")
        self.assertEqual(self.client.get("/api/chat").get_json()["messages"], [])

    def test_validation_and_login(self):
        self.assertEqual(self.client.post("/api/chat", json={"message": "hi"}).status_code, 401)
        self.as_reporter()
        self.assertEqual(self.client.post("/api/chat", json={"message": "  "}).status_code, 422)
        self.assertEqual(self.client.post("/api/chat", json={"message": "a" * 501}).status_code, 422)


# ------------------------------------------------------------------ fundraising (test mode)

class CampaignTests(FeatureCase):
    GOOD = {"title": "Rasuwa flood relief", "description": "Food and tarpaulins", "goal_amount": 1000, "village_id": 1}

    def create(self, **overrides):
        return self.client.post("/api/campaigns", json={**self.GOOD, **overrides})

    def test_only_admin_creates_and_validation(self):
        self.as_reporter()
        self.assertEqual(self.create().status_code, 403)
        self.client.post("/api/auth/logout")
        self.as_admin()
        bad = self.create(title="x", goal_amount="abc")
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(set(bad.get_json()["errors"]), {"title", "goal_amount"})
        self.assertEqual(self.create().status_code, 201)

    def test_donation_flow(self):
        self.as_admin()
        cid = self.create().get_json()["campaign"]["id"]
        self.client.post("/api/auth/logout")
        self.as_reporter(name="Ram Sharma")
        low = self.client.post(f"/api/campaigns/{cid}/donate", json={"amount": 1})
        self.assertEqual(low.status_code, 422)
        ok = self.client.post(f"/api/campaigns/{cid}/donate", json={"amount": 250})
        self.assertEqual(ok.status_code, 201)
        self.assertTrue(ok.get_json()["transaction_ref"].startswith("TEST-"))
        self.assertIn("No real money", ok.get_json()["message"])
        self.client.post(f"/api/campaigns/{cid}/donate", json={"amount": "250"})  # numeric strings are accepted

        detail = self.client.get(f"/api/campaigns/{cid}").get_json()
        self.assertEqual(detail["campaign"]["raised"], 500.0)
        self.assertEqual(detail["campaign"]["donors"], 2)
        self.assertEqual(detail["campaign"]["percent"], 50.0)
        self.assertEqual(detail["donations"][0]["donor"], "Ram")  # first name only
        self.assertNotIn("email", json.dumps(detail))

    def test_closed_campaign_rejects_donations(self):
        self.as_admin()
        cid = self.create().get_json()["campaign"]["id"]
        self.client.post(f"/api/campaigns/{cid}/toggle")
        r = self.client.post(f"/api/campaigns/{cid}/donate", json={"amount": 100})
        self.assertEqual(r.status_code, 409)
        self.client.post(f"/api/campaigns/{cid}/toggle")  # reopen
        self.assertEqual(self.client.post(f"/api/campaigns/{cid}/donate", json={"amount": 100}).status_code, 201)

    def test_list_requires_login(self):
        self.assertEqual(self.client.get("/api/campaigns").status_code, 401)


# ------------------------------------------------------------------ frontend files

class FrontendFilesTests(ApiTestCase):
    def test_every_page_links_to_files_that_exist(self):
        root = os.path.abspath(os.path.join(self.app.root_path, "..", "..", "frontend"))
        pages = [f for f in os.listdir(root) if f.endswith(".html")]
        self.assertGreaterEqual(len(pages), 10)
        for page in pages:
            html = open(os.path.join(root, page), encoding="utf-8").read()
            for ref in re.findall(r'(?:src|href)="((?:js|css|images)/[^"]+)"', html):
                self.assertTrue(os.path.isfile(os.path.join(root, ref)), f"{page} links to missing {ref}")
            for link in re.findall(r'href="([a-z0-9-]+\.html)', html):
                self.assertIn(link, pages, f"{page} links to missing page {link}")


if __name__ == "__main__":
    unittest.main()
