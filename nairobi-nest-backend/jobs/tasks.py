from datetime import datetime

from flask import current_app

from app.models import Place, PlaceFreshness, PlaceSearchDocument, db
from ingestion.demo_catalog import demo_records, demo_sources
from ingestion.registry import get_adapter, list_enabled_adapters
from jobs.queue import complete_job, enqueue_job, fail_job
from pipeline.embedder import embed_text
from pipeline.geo import display_location, in_kenya
from pipeline.loader import load_normalized_draft, quarantine_record, store_raw_record
from search.indexer import index_all_places, index_place


def run_ingest(source_name: str, cursor=None):
    adapter = get_adapter(source_name)
    if current_app.config.get("DEMO_MODE"):
        # Replay the recorded API responses instead of calling OpenStreetMap/Wikipedia.
        records, next_cursor = demo_records(source_name), None
    else:
        records, next_cursor = adapter.fetch(cursor)
    processed = 0
    for raw in records:
        try:
            raw_record = store_raw_record(raw)
            if raw_record.status == "processed":
                continue
            draft = adapter.normalize(raw)
            # Only places inside Kenya's borders (the OSM query box also covers neighbours).
            if draft and not in_kenya(draft.latitude, draft.longitude):
                draft = None
            if not draft:
                raw_record.status = "skipped"
                db.session.commit()
                continue
            load_normalized_draft(draft, raw_record)
            processed += 1
        except Exception as exc:
            quarantine_record(raw.source_name, raw.source_id, raw.payload, str(exc))
    db.session.commit()
    if next_cursor:
        enqueue_job("ingest", {"source": source_name, "cursor": next_cursor}, priority=1)
    return processed


def run_demo_seed():
    """Load the recorded demo catalog through the normal pipeline, then tidy and index it."""
    if not current_app.config.get("DEMO_MODE"):
        return {}  # live deployments ingest from the real APIs (see .github/workflows/ingest.yml)
    if db.engine.dialect.name == "sqlite":
        # Thousands of small commits: skip the per-commit fsync. The demo database is
        # rebuilt from the snapshot, so a crash mid-load costs nothing.
        db.session.execute(db.text("PRAGMA synchronous=OFF"))
        db.session.execute(db.text("PRAGMA journal_mode=MEMORY"))
    counts = {source: run_ingest(source) for source in demo_sources()}
    run_cleanup_catalog()
    run_reindex()
    return counts


def run_reindex():
    return index_all_places()


def run_refresh_stale():
    now = datetime.utcnow()
    stale = PlaceFreshness.query.filter(PlaceFreshness.next_refresh_after <= now).limit(50).all()
    enqueued = 0
    for entry in stale:
        sources = [s.source_name for s in entry.place.sources]
        for source in sources or list_enabled_adapters():
            enqueue_job("ingest", {"source": source}, priority=0)
            enqueued += 1
            break
    return enqueued


def run_media_backfill():
    places = Place.query.filter(Place.images != None).limit(100).all()  # noqa: E711
    count = 0
    for place in places:
        if place.images:
            index_place(place)
            count += 1
    return count


def run_on_demand_fetch(intent: dict):
    for source in list_enabled_adapters()[:2]:
        enqueue_job("ingest", {"source": source, "intent": intent}, priority=5)


def run_cleanup_catalog():
    """Unpublish places outside Kenya or that aren't visitable experiences (countries, airports, hotels...).

    Ingestion now filters these out; this cleans rows stored before that filter existed.
    Curated seed places are never touched.
    """
    from pipeline.normalizer import is_discoverable

    from app.models import SearchCache

    hidden = 0
    for place in Place.query.filter(Place.is_published.is_(True)).all():
        outside_kenya = not in_kenya(place.latitude, place.longitude)
        if getattr(place, "source_name", None) in ("bootstrap", "curated_fallback") and not outside_kenya:
            continue
        if outside_kenya or not is_discoverable(place.name, place.description or ""):
            place.is_published = False
            hidden += 1
            continue
        # Replace a bare "Kenya" label with the county ("Nairobi", "Kiambu County", ...).
        better = display_location(place.latitude, place.longitude, place.location_name)
        if better and better != place.location_name:
            place.location_name = better
    # Cached search results may still hold places hidden above; they rebuild on demand.
    SearchCache.query.delete()
    db.session.commit()
    return hidden


def run_prune_cache():
    from app.services.cache_maintenance import run_cache_maintenance

    return run_cache_maintenance()


def process_job(job):
    task = job.task_type
    payload = job.payload or {}
    try:
        if task == "ingest":
            source = payload.get("source")
            if not source:
                raise ValueError("Missing source in ingest job")
            count = run_ingest(source, payload.get("cursor"))
            complete_job(job)
            return count
        if task == "reindex":
            count = run_reindex()
            complete_job(job)
            return count
        if task == "refresh_stale":
            count = run_refresh_stale()
            complete_job(job)
            return count
        if task == "media_backfill":
            count = run_media_backfill()
            complete_job(job)
            return count
        if task == "on_demand_fetch":
            run_on_demand_fetch(payload.get("intent", {}))
            complete_job(job)
            return 0
        if task == "prune_cache":
            result = run_prune_cache()
            complete_job(job)
            return result
        raise ValueError(f"Unknown task: {task}")
    except Exception as exc:
        fail_job(job, str(exc))
        raise
