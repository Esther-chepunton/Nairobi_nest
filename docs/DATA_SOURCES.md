# Kijiji Data Sources

Kijiji is a discovery platform, not a booking service. All place data is aggregated from publicly available sources with attribution. We prefer official APIs over web scraping and respect robots.txt and Terms of Service.

## Active Sources (v1)

| Source | Method | Legal basis | Reliability | Refresh cadence |
|--------|--------|-------------|-------------|-----------------|
| OpenStreetMap | Overpass API | ODbL — attribution required | 0.90 | Daily |
| Wikipedia | MediaWiki REST API | CC BY-SA — attribution required | 0.85 | Daily |
| RSS feeds | Public feed URLs | Public syndication; link back to publisher | 0.80 | Every 6 hours |
| Bootstrap seed | One-time DB migration | Internal curated starter catalog | 0.95 | N/A (legacy migration only) |

## Deferred Sources (v2+)

| Source | Status | Notes |
|--------|--------|-------|
| YouTube Data API | Configurable (`youtube.enabled: false`) | Metadata and embed URLs only per YouTube ToS |
| Official tourism HTML | Allowlist only | robots.txt enforced; domain allowlist in `config/sources.yaml` |
| Instagram / TikTok | Not implemented | Only permitted via official oEmbed when embedding is allowed |

## Sources We Do Not Scrape

- Google Maps (ToS prohibits scraping; we generate Maps links from coordinates only)
- Hotel/booking OTAs (out of scope for experience discovery)
- Any site that disallows our bot in robots.txt
- Private or login-gated content

## Attribution Policy

Every canonical place stores one or more rows in `place_sources` with:

- `source_name` — adapter identifier
- `source_url` — link to upstream record
- `attribution_text` — human-readable credit
- `fetched_at` — last successful ingest timestamp

The React frontend displays source attribution on place detail pages via `SourceAttribution`.

## Demo Snapshot

In demo mode (`DEMO_MODE=1`, the default) the app makes no calls to OpenStreetMap or
Wikipedia. `data/demo_catalog.json` holds recorded API responses (made with
`scripts/record_demo_catalog.py`), and `python -m jobs.worker run --task demo_seed`
replays them through the same normalise → Kenya check → de-duplicate → load → index
pipeline as a live ingest. The snapshot keeps the original source IDs and URLs, so
attribution works exactly as for live data.

## Geographic Scope: Kenya only, Nairobi first

- **Kenya only.** A place is stored and shown only if its coordinates fall inside Kenya's national
  border (`data/regions.geojson`, `pipeline/geo.py`). This is checked at ingest (all sources, including
  live fetches), on cached search results, and by the daily `cleanup_catalog` job. Places without
  coordinates are skipped.
- The OpenStreetMap import queries Kenya's boundary area. If a mirror times out on that, it falls back
  to a bounding box, and the border check above still removes places in neighbouring countries.
- **Nairobi first.** Ranking lifts places by region tier: Nairobi County, then the counties bordering
  it (Kiambu, Kajiado, Machakos), then day trips within 150 km of the CBD, then the rest of Kenya.
- Visitors browsing from outside Kenya (or with a wrong browser location) are treated as being in
  central Nairobi.
- Boundaries: © OpenStreetMap contributors (ODbL), simplified via Nominatim. Regenerate them if county
  borders change.

## Image Policy

- Store image URLs and license metadata only (no binary storage on Render ephemeral disk)
- Use Wikimedia Commons / Wikipedia photos of the actual place (known licences). No generic stock photos.
- Seed places store each photo's author, licence and source page in `image_credits`. Place pages show
  the credit, and the footer credits the photos used in the app's own pages (`src/lib/kenyaImages.js`).
- Where no photo of the exact venue exists, a photo of the same area or a similar Kenyan scene is used
  and marked "representative".
- Max 10 images per place; deduplicated by URL
- DMCA: contact admin to request removal of specific media URLs

## Data Freshness

| Tier | Categories | Max staleness before re-fetch |
|------|------------|-------------------------------|
| Hot | events | 7 days |
| Warm | restaurants, cafés | 30 days |
| Cold | trails, museums, parks | 90 days |

Stale places are re-enqueued by the `refresh-stale` cron job.

## User Disclaimer

Kijiji helps users discover experiences. We do not process bookings, guarantee availability, or verify opening hours in real time. Users should confirm details on official venue websites before visiting.
