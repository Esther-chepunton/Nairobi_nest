import json
import os
from datetime import datetime

from app.models import (
    Guide,
    Place,
    PlaceFreshness,
    PlaceMedia,
    PlaceSearchDocument,
    PlaceSource,
    db,
)
from search.indexer import index_place

# Guides are fictional demo people: no avatar photo, the frontend shows initials.
GUIDES = [
    {
        "name": "James Mwangi",
        "bio": "Nature guide with 8 years exploring Kenya's forests and waterfalls.",
        "languages": ["English", "Swahili"],
        "specialties": ["Nature", "Hiking", "Bird watching"],
        "price_per_hour": 2500,
        "rating": 4.9,
        "review_count": 47,
    },
    {
        "name": "Amina Hassan",
        "bio": "Cultural guide passionate about Nairobi's markets, museums, and hidden history.",
        "languages": ["English", "Swahili", "Arabic"],
        "specialties": ["Culture", "Markets", "Food"],
        "price_per_hour": 2000,
        "rating": 4.8,
        "review_count": 62,
    },
    {
        "name": "Peter Kipchoge",
        "bio": "Adventure guide specializing in Ngong Hills and Rift Valley treks.",
        "languages": ["English", "Swahili", "Kalenjin"],
        "specialties": ["Adventure", "Hiking", "Photography"],
        "price_per_hour": 3000,
        "rating": 4.9,
        "review_count": 38,
    },
    {
        "name": "Grace Wanjiku",
        "bio": "Photography guide helping you capture Kenya's most stunning landscapes.",
        "languages": ["English", "Swahili"],
        "specialties": ["Photography", "Nature", "Sunset spots"],
        "price_per_hour": 3500,
        "rating": 4.7,
        "review_count": 29,
    },
    {
        "name": "David Ochieng",
        "bio": "Wildlife expert with deep knowledge of Nairobi National Park and surrounds.",
        "languages": ["English", "Swahili"],
        "specialties": ["Wildlife", "Safari", "Conservation"],
        "price_per_hour": 4000,
        "rating": 5.0,
        "review_count": 55,
    },
]


def _backfill_place_metadata():
    updated = False
    for place in Place.query.all():
        if not place.confidence_score or place.confidence_score < 0.9:
            place.confidence_score = 0.95
            updated = True
        if not place.last_updated:
            place.last_updated = datetime.utcnow()
            updated = True
        if place.is_published is None:
            place.is_published = True
            updated = True
    if updated:
        db.session.commit()


def _backfill_sources_for_existing_places():
    """Add source attribution to places created before the ingestion migration."""
    if PlaceSource.query.first():
        return
    for place in Place.query.all():
        db.session.add(
            PlaceSource(
                place_id=place.id,
                source_name="manual_bootstrap",
                source_id=place.slug,
                source_url="https://kijiji.local/bootstrap",
                reliability_score=0.95,
                attribution_text="Curated bootstrap data (migrated from legacy seed)",
                fetched_at=datetime.utcnow(),
            )
        )
        if not PlaceFreshness.query.filter_by(place_id=place.id).first():
            db.session.add(
                PlaceFreshness(
                    place_id=place.id,
                    last_seen_at=datetime.utcnow(),
                    last_successful_ingest_at=datetime.utcnow(),
                    next_refresh_after=datetime.utcnow(),
                )
            )
        if not PlaceSearchDocument.query.filter_by(place_id=place.id).first():
            index_place(place)
    db.session.commit()


SEED_ONLY_KEYS = ("id", "image_credits")


def _load_seed():
    seed_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "data",
        "places_seed.json",
    )
    if not os.path.exists(seed_path):
        return []
    with open(seed_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _credit_text(credit):
    text = f"Photo: {credit.get('author') or 'Unknown'}, {credit.get('license') or 'see source'}, via Wikimedia Commons"
    if credit.get("representative"):
        text += " (representative image of the area)"
    return text[:300]


def _seed_image_credits(seed_row):
    """Seed credits -> Place.image_credits (the shape ingestion/photos.py uses)."""
    return {
        c["url"]: {
            "page_url": c.get("source_url"),
            "author": c.get("author"),
            "license": c.get("license"),
            "source": "Wikimedia Commons",
            # A representative photo shows the area, not this place.
            "kind": "area" if c.get("representative") else "place",
        }
        for c in seed_row.get("image_credits") or []
        if c.get("url")
    }


def _add_seed_media(place, seed_row):
    credits = {c["url"]: c for c in seed_row.get("image_credits") or []}
    for idx, url in enumerate(seed_row.get("images") or []):
        credit = credits.get(url) or {}
        db.session.add(
            PlaceMedia(
                place_id=place.id,
                url=url,
                media_type="image",
                source_name="wikimedia_commons" if credit else "manual_bootstrap",
                license=(credit.get("license") or None),
                attribution_text=_credit_text(credit) if credit else None,
                is_primary=(idx == 0),
                fetched_at=datetime.utcnow(),
            )
        )


def _sync_seed_photos(seed_rows):
    """Replace old stock photos on already-seeded places with the seed's real photos."""
    changed = False
    for row in seed_rows:
        place = Place.query.filter_by(slug=row.get("slug")).first()
        if not place or list(place.images or []) == list(row.get("images") or []):
            continue
        place.images = row.get("images") or []
        place.image_credits = _seed_image_credits(row)
        PlaceMedia.query.filter(
            PlaceMedia.place_id == place.id,
            PlaceMedia.source_name.in_(["manual_bootstrap", "wikimedia_commons"]),
        ).delete(synchronize_session=False)
        _add_seed_media(place, row)
        changed = True
    if changed:
        db.session.commit()


def _drop_stock_guide_photos():
    """Older databases gave the demo guides Unsplash stock portraits of real strangers."""
    stale = Guide.query.filter(Guide.avatar_url.like("https://images.unsplash.com/%")).all()
    for guide in stale:
        guide.avatar_url = None
    if stale:
        db.session.commit()


def bootstrap_catalog():
    """One-time bootstrap from legacy seed file into canonical DB with source attribution."""
    _backfill_place_metadata()
    places_data = _load_seed()
    _drop_stock_guide_photos()
    if Place.query.first():
        _backfill_sources_for_existing_places()
        _sync_seed_photos(places_data)
        return

    for p in places_data:
        place = Place(
            **{k: v for k, v in p.items() if k not in SEED_ONLY_KEYS},
            image_credits=_seed_image_credits(p),
            confidence_score=0.95,
            is_published=True,
            last_updated=datetime.utcnow(),
        )
        db.session.add(place)
        db.session.flush()

        db.session.add(
            PlaceSource(
                place_id=place.id,
                source_name="manual_bootstrap",
                source_id=place.slug,
                source_url="https://kijiji.local/bootstrap",
                reliability_score=0.95,
                attribution_text="Curated bootstrap data (migrated from legacy seed)",
                fetched_at=datetime.utcnow(),
            )
        )
        _add_seed_media(place, p)
        db.session.add(
            PlaceFreshness(
                place_id=place.id,
                last_seen_at=datetime.utcnow(),
                last_successful_ingest_at=datetime.utcnow(),
                next_refresh_after=datetime.utcnow(),
            )
        )
        index_place(place)

    for g in GUIDES:
        if not Guide.query.filter_by(name=g["name"]).first():
            db.session.add(Guide(**g))

    db.session.commit()
