"""Demo mode: the whole flow works with no paid APIs and no network."""

import pytest

from app.models import Place, PlaceSource, db
from app.services.bootstrap import bootstrap_catalog
from tests.conftest import make_app


@pytest.fixture
def demo_app():
    app = make_app(DEMO_MODE=True, MPESA_CONSUMER_KEY="", MPESA_CONSUMER_SECRET="", MPESA_PASSKEY="")
    with app.app_context():
        bootstrap_catalog()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def demo(demo_app):
    return demo_app.test_client()


def _demo_session(client):
    res = client.post("/api/auth/demo")
    assert res.status_code == 200, res.get_json()
    return {"Authorization": f"Bearer {res.get_json()['token']}"}


def _book(client, headers):
    guide = client.get("/api/guides").get_json()["guides"][0]
    res = client.post(
        "/api/guide-bookings",
        json={"guide_id": guide["id"], "date": "2030-01-15", "duration_hours": 2},
        headers=headers,
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()["id"]


def test_meta_reports_demo(demo, client):
    assert demo.get("/api/meta").get_json()["payments"] == "simulated"
    assert client.get("/api/meta").get_json()["demo_mode"] is False


def test_demo_account_is_reused(demo):
    first = demo.post("/api/auth/demo").get_json()["user"]
    second = demo.post("/api/auth/demo").get_json()["user"]
    assert first["id"] == second["id"] and first["email"] == "demo@kijiji.test"


def test_demo_login_disabled_outside_demo(client):
    assert client.post("/api/auth/demo").status_code == 404


def test_full_demo_payment_flow(demo):
    headers = _demo_session(demo)
    booking_id = _book(demo, headers)

    # No Daraja keys and network blocked by the conftest fixture: this must not call out.
    res = demo.post("/api/mpesa-payment", json={"guide_booking_id": booking_id, "phone_number": "0712345678"}, headers=headers)
    assert res.status_code == 200 and res.get_json()["demo"] is True
    status = demo.get(f"/api/guide-bookings/{booking_id}/payment-status", headers=headers).get_json()
    assert status["status"] == "awaiting_payment"

    res = demo.post("/api/mpesa-demo/respond", json={"guide_booking_id": booking_id, "action": "approve"}, headers=headers)
    assert res.get_json()["status"] == "confirmed"
    status = demo.get(f"/api/guide-bookings/{booking_id}/payment-status", headers=headers).get_json()
    assert status["status"] == "confirmed" and status["mpesa_receipt"].startswith("DEMO")

    # Replays are ignored, same as a repeated Safaricom callback.
    res = demo.post("/api/mpesa-demo/respond", json={"guide_booking_id": booking_id, "action": "cancel"}, headers=headers)
    assert res.status_code == 409


@pytest.mark.parametrize("action, status", [("cancel", "cancelled"), ("insufficient_funds", "failed"), ("wrong_pin", "failed")])
def test_demo_payment_failures_then_retry(demo, action, status):
    headers = _demo_session(demo)
    booking_id = _book(demo, headers)
    pay = {"guide_booking_id": booking_id, "phone_number": "0712345678"}
    demo.post("/api/mpesa-payment", json=pay, headers=headers)
    assert demo.post("/api/mpesa-demo/respond", json={"guide_booking_id": booking_id, "action": action}, headers=headers).get_json()["status"] == status
    # The same booking can be paid again after a failure.
    assert demo.post("/api/mpesa-payment", json=pay, headers=headers).status_code == 200
    assert demo.post("/api/mpesa-demo/respond", json={"guide_booking_id": booking_id, "action": "approve"}, headers=headers).get_json()["status"] == "confirmed"


def test_demo_respond_is_disabled_outside_demo(client, auth_headers):
    res = client.post("/api/mpesa-demo/respond", json={"guide_booking_id": 1}, headers=auth_headers)
    assert res.status_code == 404


def test_simulated_weather_needs_no_key(demo):
    data = demo.get("/api/weather").get_json()
    assert data["source"] == "simulated" and 5 < data["temp_c"] < 32


def test_demo_seed_replays_recorded_catalog(demo_app, monkeypatch):
    from ingestion import demo_catalog
    from jobs.tasks import run_demo_seed

    fake = {
        "sources": {
            "openstreetmap": [
                {"source_id": "node/1", "source_url": "https://www.openstreetmap.org/node/1",
                 "payload": {"tags": {"name": "Uhuru Gardens", "leisure": "park"}, "lat": -1.3200, "lon": 36.8050}},
                {"source_id": "node/2", "source_url": "https://www.openstreetmap.org/node/2",
                 "payload": {"tags": {"name": "Moshi Viewpoint", "tourism": "viewpoint"}, "lat": -3.3349, "lon": 37.3404}},
            ]
        }
    }
    monkeypatch.setattr(demo_catalog, "_catalog", lambda: fake)
    counts = run_demo_seed()
    assert counts == {"openstreetmap": 1}  # the Tanzanian record is dropped by the Kenya check
    place = Place.query.filter_by(name="Uhuru Gardens").one()
    assert place.is_published
    assert PlaceSource.query.filter_by(place_id=place.id, source_name="openstreetmap").count() == 1
