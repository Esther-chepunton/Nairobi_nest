"""Neighbourhood search: "cafés in Westlands" must search around Westlands, not the CBD."""

from app.services.recommendation_engine import recommend_places_from_dicts
from pipeline.normalizer import infer_moods_companions
from ingestion.config_loader import load_taxonomy_config
from search.query_parser import parse_query

WESTLANDS = (-1.2676, 36.8108)


def _cafe(name, lat, lon):
    return {
        "place_key": f"test:{name}",
        "name": name,
        "category": "cafe",
        "location_name": "Nairobi",
        "latitude": lat,
        "longitude": lon,
        "confidence_score": 0.7,
    }


def test_parse_named_area_sets_search_point():
    parsed = parse_query("quiet cafés in Westlands", {})
    assert parsed["area"] == "westlands"
    assert (parsed["latitude"], parsed["longitude"]) == WESTLANDS


def test_named_area_wins_over_callers_point():
    parsed = parse_query("cafes in westlands", {"latitude": -1.2841, "longitude": 36.8233})
    assert (parsed["latitude"], parsed["longitude"]) == WESTLANDS


def test_multi_word_area_and_whole_words_only():
    assert parse_query("brunch in spring valley", {})["area"] == "spring valley"
    # "karen" must not match inside another word.
    assert "area" not in parse_query("karenina bookshop", {})


def test_city_wide_query_is_not_near_you():
    parsed = parse_query("museums in Nairobi", {})
    assert parsed.get("city_wide") is True
    assert "area" not in parsed


def test_westlands_cafes_outrank_cbd_cafes():
    cbd = [_cafe(f"CBD Cafe {i}", -1.2850 - i * 0.0003, 36.8190) for i in range(6)]
    westlands = [_cafe("Westlands Cafe", -1.2690, 36.8095)]
    intent = parse_query("quiet cafes in Westlands", {})
    ranked = recommend_places_from_dicts(cbd + westlands, intent, limit=7)
    assert ranked[0]["place"]["name"] == "Westlands Cafe"
    assert all(r["score"] <= 1.0 for r in ranked)
    assert any("from Westlands" in reason for reason in ranked[0]["match_reasons"])


def test_distance_reason_is_a_distance_not_a_drive_time():
    intent = {"q": "coffee", "latitude": WESTLANDS[0], "longitude": WESTLANDS[1]}
    ranked = recommend_places_from_dicts([_cafe("CBD Cafe", -1.2850, 36.8190)], intent)
    reasons = " ".join(ranked[0]["match_reasons"])
    assert "km from you" in reasons and "min away" not in reasons


def test_cafes_are_not_tagged_romantic_by_category_alone():
    moods, _ = infer_moods_companions("Bean There", "Bean There — listed on OpenStreetMap.", ["cafe"], load_taxonomy_config())
    assert moods == []


def test_maps_link_follows_current_coordinates():
    from app.models import Place, google_maps_link_for

    # A link stored before a merge moved the place must not win over its coordinates.
    place = Place(name="Java House", latitude=-1.2696135, longitude=36.8092479,
                  google_maps_url="https://www.google.com/maps/search/?api=1&query=-1.2672686,36.8173001")
    assert place.google_maps_link() == "https://www.google.com/maps/search/?api=1&query=-1.269613,36.809248"
    # Tiny values near the equator stay plain decimals, not 1e-07.
    assert google_maps_link_for(-1e-07, 36.5012756).endswith("query=-0.000000,36.501276")
    assert google_maps_link_for(None, 36.8) is None
