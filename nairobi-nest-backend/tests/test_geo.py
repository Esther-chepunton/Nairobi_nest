"""Kenya-only, Nairobi-first rules."""

import pytest

from app.models import Place, SearchCache, db
from app.services.live_discovery import is_servable_payload
from jobs.tasks import run_cleanup_catalog
from pipeline.geo import NAIROBI_CBD, in_kenya, location_or_nairobi, region_for


@pytest.mark.parametrize(
    "name, lat, lon, tier",
    [
        ("Karura Forest", -1.2357, 36.8360, 1),
        ("Giraffe Centre", -1.3758, 36.7445, 1),
        ("Ngong Hills (Kajiado)", -1.3937, 36.6424, 2),
        ("Machakos town", -1.5177, 37.2634, 2),
        ("Lake Naivasha", -0.7700, 36.4020, 3),
        ("Mombasa", -4.0435, 39.6682, 4),
        ("Kisumu", -0.0917, 34.7680, 4),
        ("Busia, Kenya side", 0.4608, 34.1115, 4),
    ],
)
def test_kenyan_places_get_a_tier(name, lat, lon, tier):
    assert region_for(lat, lon)["tier"] == tier, name


@pytest.mark.parametrize(
    "name, lat, lon",
    [
        ("Kampala, Uganda", 0.3476, 32.5825),
        ("Busia, Uganda side", 0.4650, 34.0880),
        ("Butiama, Tanzania (Nyerere Museum)", -1.7625, 33.9601),
        ("Namanga, Tanzania side", -2.5600, 36.7950),
        ("Moshi, Tanzania", -3.3349, 37.3404),
        ("London", 51.5072, -0.1276),
        ("No coordinates", None, None),
    ],
)
def test_places_outside_kenya_are_rejected(name, lat, lon):
    assert not in_kenya(lat, lon), name
    assert region_for(lat, lon) is None


def test_visitor_outside_kenya_is_treated_as_in_nairobi():
    assert location_or_nairobi(51.5072, -0.1276) == NAIROBI_CBD
    assert location_or_nairobi(-1.30, 36.80) == (-1.30, 36.80)


def _add_place(name, lat, lon, **extra):
    place = Place(
        name=name, slug=name.lower().replace(" ", "-"), category="museum",
        description=extra.pop("description", "A place to visit."), location_name="Somewhere",
        latitude=lat, longitude=lon, is_published=True, confidence_score=0.99, **extra,
    )
    db.session.add(place)
    db.session.commit()
    return place


def test_search_never_returns_places_outside_kenya(client):
    _add_place("Mwalimu Julius Nyerere Museum", -1.7625, 33.9601)
    res = client.post("/api/search", json={"q": "museum"})
    names = [r["place"]["name"] for r in res.get_json()["places"]]
    assert "Mwalimu Julius Nyerere Museum" not in names
    assert names, "Kenyan museums should still be returned"


def test_nairobi_ranks_above_rest_of_kenya_for_same_match(client):
    # Identical apart from location; the Mombasa one has a higher confidence score.
    _add_place("Coast Art Museum", -4.0435, 39.6682, description="Art museum")
    _add_place("City Art Museum", -1.2833, 36.8167, description="Art museum")
    res = client.post("/api/search", json={"q": "art museum"})
    names = [r["place"]["name"] for r in res.get_json()["places"]]
    assert names.index("City Art Museum") < names.index("Coast Art Museum")
    top = res.get_json()["places"][names.index("City Art Museum")]
    assert "In Nairobi" in top["match_reasons"]


def test_visitor_abroad_still_gets_nairobi_first(client):
    res = client.post("/api/recommendations", json={"mood": "chill", "latitude": 51.5, "longitude": -0.12})
    places = res.get_json()["places"]
    assert places
    assert all(in_kenya(p["place"]["latitude"], p["place"]["longitude"]) for p in places)
    assert region_for(places[0]["place"]["latitude"], places[0]["place"]["longitude"])["tier"] <= 2


def test_cached_payloads_are_rechecked():
    assert not is_servable_payload({"name": "Moshi Cafe", "latitude": -3.33, "longitude": 37.34})
    assert not is_servable_payload({"name": "Wilson Airport", "latitude": -1.32, "longitude": 36.81})
    assert is_servable_payload({"name": "Karura Forest", "latitude": -1.2357, "longitude": 36.836})


def test_cleanup_hides_outside_kenya_and_clears_cache(app):
    outside = _add_place("Moshi Coffee Tour", -3.3349, 37.3404)
    inside = _add_place("Karura Picnic Site", -1.2357, 36.8360)
    db.session.add(SearchCache(query_hash="q", intent_hash="i", results=[]))
    db.session.commit()

    run_cleanup_catalog()

    assert db.session.get(Place, outside.id).is_published is False
    assert db.session.get(Place, inside.id).is_published is True
    assert SearchCache.query.count() == 0


def test_osm_falls_back_to_bbox_when_area_query_times_out(app, monkeypatch):
    from ingestion.registry import get_adapter

    adapter = get_adapter("openstreetmap")
    sent = []

    class Resp:
        def json(self):
            return {"elements": [{"type": "node", "id": 1, "lat": -1.29, "lon": 36.82, "tags": {"name": "Uhuru Park", "leisure": "park"}}]}

    def fake_post(url, data=None, **kwargs):
        sent.append(data["data"])
        if "area.ke" in data["data"]:
            raise RuntimeError("504 Gateway Timeout")
        return Resp()

    monkeypatch.setattr(adapter.client, "post", fake_post)
    records, cursor = adapter.fetch()
    assert len(sent) == 2 and "area.ke" in sent[0] and "area.ke" not in sent[1]
    assert [r.payload["tags"]["name"] for r in records] == ["Uhuru Park"]
    assert cursor == {"done": True}
