# kijiji-mcp

An [MCP](https://modelcontextprotocol.io) server for **Kijiji**, so Claude (or any MCP client) can find places and experiences in Kenya.
Ask *"find quiet cafés in Westlands"* and Claude calls `search_places`, which calls the Kijiji API.

**Live endpoint: `https://kijiji-mcp.vercel.app/mcp`** (backed by `https://kijiji-backend.onrender.com`)

```
Claude ──MCP──▶ kijiji-mcp (this folder, Vercel) ──HTTP──▶ Kijiji API (../nairobi-nest-backend, Render)
                                                              └─ OpenStreetMap / Wikipedia, 15-min search cache
```

## Tools

All tools are read-only. Booking and payments are deliberately not exposed.

| Tool | What it does | API call |
|---|---|---|
| `search_places` | Natural-language search, with optional category, mood, companions, budget (KES), time and location | `POST /api/search` |
| `get_place` | Full details for one place: story, tips, hours, sources, nearby places | `GET /api/places/{ref}` |
| `list_featured_places` | Trending places or hidden gems | `GET /api/places?trending=true` / `?hidden_gem=true` |
| `list_guides` | Local guides, filterable by specialty | `GET /api/guides` |
| `get_weather` | Current Nairobi weather, to pick indoor or outdoor plans | `GET /api/weather` |

Results are trimmed to the fields a model needs, so a search for 8 places stays small.

## Configuration

| Variable | Default | |
|---|---|---|
| `KIJIJI_API_URL` | `http://localhost:10000` | Base URL of the Kijiji API |
| `KIJIJI_TIMEOUT_MS` | `75000` | Long enough for Render's free tier to wake up |

When the API's `DEMO_MODE` is on (its default), places come from a recorded OpenStreetMap/Wikipedia snapshot and weather is simulated.
Check `GET /api/meta` on the API to see which mode it is in.

## Run locally

```bash
npm install
npm run smoke            # calls every tool in-process against KIJIJI_API_URL
npm run dev:http         # HTTP endpoint at http://localhost:3333/mcp
npm run smoke -- http://localhost:3333/mcp   # same checks over HTTP
```

Claude Code, over stdio:

```bash
npm run build
claude mcp add --transport http kijiji https://kijiji-mcp.vercel.app/mcp
# or run it locally over stdio:
claude mcp add kijiji --env KIJIJI_API_URL=https://kijiji-backend.onrender.com -- node /path/to/mcp/dist/src/stdio.js
```

## Deploy to Vercel

The Vercel project `kijiji-mcp` is linked to this repo with **Root Directory** `mcp`, so every push to `main` that touches `mcp/` redeploys it.
`KIJIJI_API_URL` is set in the project's environment variables. `vercel.json` builds with `npm run typecheck`, serves `public/` at the root,
and routes `/mcp` to the function in `api/mcp.ts` (Streamable HTTP, stateless: each request gets a fresh server).
Preview deployments are behind Vercel Authentication; production is public.

## Connect to Claude

In Claude, go to **Settings → Connectors → Add custom connector** and paste `https://kijiji-mcp.vercel.app/mcp`.
The server has no authentication: it only reads public place data.
