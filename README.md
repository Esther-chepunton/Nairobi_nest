# Kijiji

Discover experiences worth remembering: a discovery platform for Kenya. Tell it your mood,
how much time you have, your budget and who you're with, and it ranks places to go.
Save favourites, build day plans you can share, and book a local guide with **M-Pesa**.

**Stack:** React 19 + Vite + Tailwind · Flask + SQLAlchemy · Postgres (Neon) · OpenStreetMap & Wikipedia data · Safaricom Daraja (M-Pesa STK Push)

**Live demo: [nairobi-nest.vercel.app](https://nairobi-nest.vercel.app)**. Click **Sign in → Try the demo account**,
then book a guide and pay on the on-screen phone (no real money moves). The free API server sleeps
when idle, so the first load can take up to a minute.

| Home | Map of greater Nairobi |
|------|------------------------|
| ![Home page: mood, time, budget and company search](docs/screenshots/home.jpg) | ![Map with places across greater Nairobi](docs/screenshots/map.jpg) |
| **Place page** | **Simulated M-Pesa payment (demo mode)** |
| ![Karura Forest place page with nearby places](docs/screenshots/place.jpg) | ![On-screen phone asking for the M-Pesa PIN](docs/screenshots/mpesa-demo.jpg) |

## Demo mode (default)

The deployed portfolio version runs with **no paid or keyed APIs**, but every flow works end to end:

| Piece | Demo mode (`DEMO_MODE=1`) | Live mode (`DEMO_MODE=0`) |
|-------|---------------------------|---------------------------|
| Places & map | ~3,000 real Kenyan places from a recorded OpenStreetMap + Wikipedia snapshot (`data/demo_catalog.json`), loaded through the normal ingestion pipeline | Daily ingest from the live APIs |
| M-Pesa | Simulated STK push: an on-screen phone asks for a PIN; approve, cancel, wrong PIN or insufficient balance all feed a Daraja-shaped callback into the real callback handler | Safaricom Daraja (sandbox or production) |
| Weather | Simulated Nairobi weather (daily temperature curve, rainy-season showers) | OpenWeather |
| Accounts | Sign-up works, plus a one-click **Try the demo account** | Sign-up only |
| Map tiles | OpenStreetMap's own tiles, no key, darkened with CSS | Same |

The app shows a **Demo** badge and footer note whenever demo mode is on (from `GET /api/meta`).
To switch to real data, set `DEMO_MODE=0` and provide `DATABASE_URL`, the Daraja keys and
optionally `OPENWEATHER_API_KEY`. Refresh the snapshot with `python scripts/record_demo_catalog.py`.

## Features

- **Intent search & recommendations.** Scores places on search text, distance, budget, time, mood, companions and your saved interests, and explains each match.
- **Favourites, visited places, "because you liked…"**
- **Day planner** with shareable public links
- **Guide booking + M-Pesa STK Push.** The phone gets a PIN prompt. The booking is confirmed by the Daraja callback, or by polling Daraja's STK query when the callback can't reach the server (e.g. localhost).
- **Kenya only, Nairobi first.** Places outside Kenya's border are never stored or shown. Ranking favours Nairobi, then its neighbouring counties (Kiambu, Kajiado, Machakos), then day trips.
- **Data pipeline.** A daily GitHub Action ingests OpenStreetMap + Wikipedia, de-duplicates, filters out non-experiences (cities, airports, hotels) and rebuilds the search index. Every place shows its source attribution and photo credit.

## Local development

### Backend (port 10000)

```bash
cd nairobi-nest-backend
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env       # macOS/Linux: cp .env.example .env
python run.py
```

On first start it creates the SQLite database and seeds curated places and guides.
Load the full demo catalog (about 2 minutes, once) with:

```bash
python -m jobs.worker run --task demo_seed
```

In live mode (`DEMO_MODE=0`), pull real data instead with
`python -m jobs.worker run --task ingest --source openstreetmap`
(set `OVERPASS_URL` in `.env` if the default Overpass server is slow from your network).

### Frontend (port 5173)

```bash
npm install
npm run dev
```

`.env.development` points the app at `http://localhost:10000`.

### M-Pesa sandbox (live mode)

In demo mode no keys are needed: pay with any Kenyan number and answer the on-screen phone.

1. Create an app at [developer.safaricom.co.ke](https://developer.safaricom.co.ke) and copy its consumer key/secret.
2. Put them in `nairobi-nest-backend/.env` with `MPESA_SHORTCODE=174379` and the sandbox passkey from the Daraja simulator.
3. Book a guide and pay with the sandbox test number `0708374149`.

### Tests

```bash
cd nairobi-nest-backend && python -m pytest     # backend (network calls are blocked in tests)
npm run lint && npm run build                    # frontend
```

CI runs both on every push (`.github/workflows/ci.yml`).

## Deployment (all free tiers)

| Piece | Service |
|-------|---------|
| Frontend | Vercel (`vercel.json` handles client-side routes). Set `VITE_API_URL` to the Render URL. |
| API | Render free web service, via `render.yaml` |
| Database | Neon Postgres free. Paste the connection string as `DATABASE_URL` on Render. |
| Daily data refresh | GitHub Actions (`.github/workflows/ingest.yml`). Skipped until you add `DATABASE_URL` as a repo secret (demo mode needs no refresh). |
| Payments | Simulated in demo mode; Safaricom Daraja sandbox in live mode |

Free Render services sleep when idle, so the first request after a quiet spell takes ~30–60 s.
The app shows a "waking up the server" message meanwhile.

## Routes

| Route | Description |
|-------|-------------|
| `/` | Home: trending, hidden gems, map, moods |
| `/discover` | Intent search form |
| `/results` | Personalised recommendations |
| `/places/:id` | Place detail with sources |
| `/map` | Map explorer |
| `/favorites` | Saved places (sign-in) |
| `/itineraries` | Day planner (sign-in) |
| `/itinerary/:token` | Shared day plan (public) |
| `/guides`, `/guides/book` | Local guides, booking + M-Pesa (sign-in) |
| `/profile` | Preferences and guide bookings (sign-in) |

See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) for data sources and attribution policy.
