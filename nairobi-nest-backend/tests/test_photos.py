"""Place photos: which lookups a place's tags allow, and how they're credited."""

from ingestion import photos
from ingestion.photos import credit_line, photo_fields, photo_for_tags, photo_keys


def test_keys_in_order_of_how_likely_they_show_the_place():
    tags = {
        "brand:wikidata": "Q6932113",
        "wikipedia": "en:Karura Forest",
        "wikidata": "Q6372950",
        "image": "https://commons.wikimedia.org/wiki/File:Karura_Forest_Nairobi_05.JPG",
    }
    assert photo_keys(tags) == [
        "commons:Karura Forest Nairobi 05.JPG",
        "wikidata:Q6372950",
        "wikipedia:en:Karura Forest",
        "brand:Q6932113",
    ]


def test_commons_category_tag_even_with_a_pasted_url():
    tags = {"wikimedia_commons": "Category:https://commons.wikimedia.org/wiki/Category:Giraffe_Centre"}
    assert photo_keys(tags) == ["commonscat:Giraffe Centre"]


def test_non_image_links_and_bad_ids_are_ignored():
    assert photo_keys({"image": "https://example.com/page", "wikidata": "not-an-id"}) == []


def test_recorded_result_wins_including_a_recorded_miss(monkeypatch):
    dead = "https://kc.example.org/a.jpg"
    monkeypatch.setattr(photos, "_recorded", lambda: {
        f"url:{dead}": None,
        "wikidata:Q1": {"url": "https://upload.wikimedia.org/x.jpg", "page_url": "p", "author": "A",
                        "license": "CC BY 4.0", "source": "Wikimedia Commons", "kind": "place"},
    })
    # The dead link was checked and recorded as missing, so the Wikidata photo is used.
    photo = photo_for_tags({"image": dead, "wikidata": "Q1"})
    assert photo["url"] == "https://upload.wikimedia.org/x.jpg"


def test_unrecorded_commons_file_still_shows_with_its_file_page(monkeypatch):
    monkeypatch.setattr(photos, "_recorded", lambda: {})
    photo = photo_for_tags({"wikimedia_commons": "File:Fort Jesus.jpg"})
    assert photo["url"].startswith("https://commons.wikimedia.org/wiki/Special:FilePath/Fort_Jesus.jpg")
    assert photo["page_url"] == "https://commons.wikimedia.org/wiki/File:Fort_Jesus.jpg"


def test_needs_recorder_without_recording(monkeypatch):
    monkeypatch.setattr(photos, "_recorded", lambda: {})
    assert photo_for_tags({"wikidata": "Q1", "brand:wikidata": "Q2"}) is None


def test_credit_lines():
    assert credit_line({"author": "Ninaras", "license": "CC BY 4.0", "source": "Wikimedia Commons",
                        "kind": "place"}) == "Photo: Ninaras, CC BY 4.0, via Wikimedia Commons"
    assert credit_line({"license": "CC0", "source": "Wikimedia Commons", "kind": "brand"}) \
        == "Logo: CC0, via Wikimedia Commons"
    assert credit_line({"source": "OpenStreetMap", "kind": "place"}) == "Photo: via OpenStreetMap"
    assert credit_line(None) == ""


def test_photo_fields_split_url_from_credit():
    images, credits = photo_fields({"url": "u", "author": "A", "kind": "place"})
    assert images == ["u"] and credits == {"u": {"author": "A", "kind": "place"}}
    assert photo_fields(None) == ([], {})
