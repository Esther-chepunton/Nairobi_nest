"""Recorded OpenStreetMap / Wikipedia responses used instead of the live APIs in demo mode.

The file is produced by scripts/record_demo_catalog.py and replayed through the same
normalise/load pipeline as a live ingest, so demo data takes the real code path.
"""

import json
import os
from datetime import datetime
from functools import lru_cache

from ingestion.base import RawRecord

DEMO_CATALOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "demo_catalog.json"
)


@lru_cache(maxsize=1)
def _catalog():
    if not os.path.exists(DEMO_CATALOG_PATH):
        return {"sources": {}}
    with open(DEMO_CATALOG_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def demo_records(source_name: str) -> list[RawRecord]:
    rows = _catalog().get("sources", {}).get(source_name, [])
    fetched_at = datetime.utcnow()
    return [
        RawRecord(
            source_name=source_name,
            source_id=row["source_id"],
            source_url=row["source_url"],
            payload=row["payload"],
            fetched_at=fetched_at,
        )
        for row in rows
    ]


def demo_sources() -> list[str]:
    return list(_catalog().get("sources", {}))
