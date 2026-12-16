"""A chosen interest (Explore form "Museums") ranks matching places first and only falls
back to other kinds of place, at a partial fit, when there are too few matches."""

from app.models import Place, db
from app.services.recommendation_engine import recommend_places_from_dicts

CBD = (-1.286389, 36.817223)
# What src/pages/Discover.jsx sends: the location field doubles as the query.
FORM_INTENT = {
    "q": "Nairobi",
    "location": "Nairobi",
    "latitude": CBD[0],
    "longitude": CBD[1],
    "mood": "peaceful",
    "time_available_minutes": 180,
    "companions": "solo",
    "category": "museum",
    "budget_max": 999999,
}


def _place(name, category, lat, lon):
    return {
        "place_key": f"test:{name}",
        "name": name,
        "category": category,
        "location_name": "Nairobi",
        "latitude": lat,
        "longitude": lon,
        "confidence_score": 0.8,
    }


def test_matches_rank_first_and_fallbacks_are_partial_fits():
    near = [_place(f"Restaurant {i}", "restaurant", CBD[0] - i * 0.0005, CBD[1]) for i in range(5)]
    museum = _place("Far Museum", "museum", CBD[0] - 0.05, CBD[1])  # ~5.5 km out
    ranked = recommend_places_from_dicts(near + [museum], FORM_INTENT, limit=4)

    assert ranked[0]["place"]["name"] == "Far Museum"
    assert "Museum spot" in ranked[0]["match_reasons"]
    # Too few museums: the rest of the list is filled, but none claims to fit fully.
    assert len(ranked) == 4
    for item in ranked[1:]:
        assert item["score"] <= 0.65
        assert item["match_reasons"][0] == "Not a museum, nearby alternative"


def test_category_tag_counts_as_a_match():
    gallery = {**_place("Art Space", "cultural", CBD[0], CBD[1]), "tags": ["museum", "indoor"]}
    ranked = recommend_places_from_dicts([gallery], FORM_INTENT)
    assert "Museum spot" in ranked[0]["match_reasons"]


def test_explore_form_museum_search_returns_museums(client):
    # Crowd the CBD with "Nairobi" places: before the fix these filled the capped
    # candidate list ahead of the museums, which then never reached the ranking.
    for i in range(450):
        db.session.add(
            Place(
                name=f"Nairobi Eatery {i}",
                slug=f"nairobi-eatery-{i}",
                category="restaurant",
                location_name="Nairobi",
                latitude=CBD[0] + (i % 30) * 0.0002,
                longitude=CBD[1] + (i // 30) * 0.0002,
                confidence_score=0.9,
                is_published=True,
            )
        )
    db.session.add(
        Place(
            name="Quiet Gallery",
            slug="quiet-gallery",
            category="museum",
            location_name="Westlands",
            latitude=CBD[0] + 0.02,
            longitude=CBD[1] - 0.01,
            confidence_score=0.6,
            is_published=True,
        )
    )
    db.session.commit()

    res = client.post("/api/recommendations/explain", json=FORM_INTENT)
    assert res.status_code == 200
    places = res.get_json()["places"]
    assert places
    museums = [p for p in places if p["place"]["category"] == "museum"]
    assert museums, [p["place"]["name"] for p in places]
    assert "Quiet Gallery" in [p["place"]["name"] for p in museums]
    # Every museum outranks every non-museum, and no non-museum shows a full fit.
    first_other = next((i for i, p in enumerate(places) if p["place"]["category"] != "museum"), len(places))
    assert all(p["place"]["category"] == "museum" for p in places[:first_other])
    assert all(p["score"] < 1.0 for p in places[first_other:])
