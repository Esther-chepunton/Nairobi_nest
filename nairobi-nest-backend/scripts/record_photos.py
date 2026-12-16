"""Record free, credited photos for the demo catalog's places into data/demo_photos.json.

Reads the recorded OpenStreetMap and Wikipedia data (data/demo_catalog.json), collects
every photo lookup its tags allow (see ingestion/photos.py), resolves them with the
Wikidata, Wikipedia and Wikimedia Commons APIs, and saves the results. Ingestion then
reads this file, so building the demo needs no network.

Usage (from nairobi-nest-backend/):
    python scripts/record_photos.py

Re-run after scripts/record_demo_catalog.py.
"""

import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402  (first, as in record_demo_catalog.py: avoids an import cycle)
from ingestion.config_loader import load_sources_config  # noqa: E402
from ingestion.demo_catalog import DEMO_CATALOG_PATH  # noqa: E402
from ingestion.http_client import HttpClient  # noqa: E402
from ingestion.photos import PHOTOS_PATH, photo_keys, resolve_keys  # noqa: E402


def catalog_keys(catalog):
    keys = []
    for row in catalog["sources"].get("openstreetmap", []):
        keys += photo_keys(row["payload"].get("tags") or {})
    for row in catalog["sources"].get("wikipedia", []):
        title = row["payload"].get("title")
        if title:
            keys.append(f"wikipedia:en:{title}")
    return sorted(set(keys))


def main():
    with open(DEMO_CATALOG_PATH, encoding="utf-8") as fh:
        catalog = json.load(fh)
    keys = catalog_keys(catalog)
    print(f"{len(keys)} lookups:", dict(Counter(k.split(":", 1)[0] for k in keys)))

    ua = load_sources_config().get("default_user_agent", "KijijiDiscoveryBot/1.0")
    # The HTTP client's rate limiter keeps its state in the database: use a throwaway one.
    app = create_app({"DEMO_MODE": False, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        client = HttpClient(user_agent=ua, requests_per_minute=60)
        photos = resolve_keys(client, keys)

    found = Counter(k.split(":", 1)[0] for k, p in photos.items() if p)
    print("resolved to a photo:", dict(found), f"({sum(found.values())} of {len(photos)})")
    with open(PHOTOS_PATH, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "attribution": "Images from Wikimedia Commons; each photo's author and licence are recorded with it.",
                "photos": dict(sorted(photos.items())),
            },
            fh,
            ensure_ascii=False,
            indent=1,
        )
    print(f"Wrote {PHOTOS_PATH} ({os.path.getsize(PHOTOS_PATH) // 1024} KB)")


if __name__ == "__main__":
    main()
