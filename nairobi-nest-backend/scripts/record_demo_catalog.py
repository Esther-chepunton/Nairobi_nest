"""Record a snapshot of the real OpenStreetMap + Wikipedia responses for demo mode.

Demo mode replays this file through the normal ingestion pipeline (normalise ->
Kenya check -> dedupe -> load -> index) instead of calling the live APIs, so the
portfolio deployment shows ~2,000 real Kenyan places with no network dependency.

Usage (from nairobi-nest-backend/):
    OVERPASS_URL=https://maps.mail.ru/osm/tools/overpass/api/interpreter \
        python scripts/record_demo_catalog.py

Only records that normalise to a discoverable place inside Kenya are kept.
"""

import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402  (imports config, which loads .env)
from ingestion.demo_catalog import DEMO_CATALOG_PATH  # noqa: E402
from ingestion.registry import get_adapter  # noqa: E402
from pipeline.geo import in_kenya  # noqa: E402

SOURCES = ("openstreetmap", "wikipedia")


def _slim(source_name, payload):
    # The OSM payload repeats every tag inside "element"; normalisation never reads it.
    if source_name == "openstreetmap":
        return {k: v for k, v in payload.items() if k != "element"}
    return payload


def record_source(source_name):
    adapter = get_adapter(source_name)
    kept, cursor = [], None
    while True:
        records, cursor = adapter.fetch(cursor)
        for raw in records:
            draft = adapter.normalize(raw)
            if draft and in_kenya(draft.latitude, draft.longitude):
                kept.append(
                    {
                        "source_id": raw.source_id,
                        "source_url": raw.source_url,
                        "payload": _slim(source_name, raw.payload),
                    }
                )
        if not cursor or cursor.get("done"):
            break
    print(f"{source_name}: kept {len(kept)} records")
    return kept


def main():
    app = create_app({"DEMO_MODE": False, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        catalog = {
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "attribution": "© OpenStreetMap contributors (ODbL); Wikipedia (CC BY-SA)",
            "sources": {name: record_source(name) for name in SOURCES},
        }
    with open(DEMO_CATALOG_PATH, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote {DEMO_CATALOG_PATH} ({os.path.getsize(DEMO_CATALOG_PATH) // 1024} KB)")


if __name__ == "__main__":
    main()
