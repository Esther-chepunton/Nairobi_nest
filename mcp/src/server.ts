import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import type { CallToolResult } from "@modelcontextprotocol/sdk/types.js";
import { z } from "zod";
import {
  compactPlace,
  detailedPlace,
  type Guide,
  KijijiApiError,
  kijijiFetch,
  type Place,
  type SearchResult,
} from "./kijiji.js";

const READ_ONLY = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: true } as const;

function ok(data: unknown): CallToolResult {
  return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
}

async function run(fn: () => Promise<unknown>): Promise<CallToolResult> {
  try {
    return ok(await fn());
  } catch (err) {
    const message = err instanceof KijijiApiError ? err.message : `Unexpected error: ${String(err)}`;
    return { isError: true, content: [{ type: "text", text: message }] };
  }
}

export function createServer(): McpServer {
  const server = new McpServer(
    { name: "kijiji", version: "1.0.0" },
    {
      instructions:
        "Kijiji finds places and experiences in Kenya, mostly Nairobi: cafés, restaurants, parks, trails, museums, markets and viewpoints. " +
        "Start with search_places for any request about where to go. Use get_place with a result's `ref` for details and nearby spots. " +
        "Prices are in Kenyan shillings (KES). Cite the place's maps link when recommending it.",
    },
  );

  server.registerTool(
    "search_places",
    {
      title: "Search places in Kenya",
      description:
        "Find places and experiences in Kenya (mostly Nairobi) from a natural-language request, e.g. 'quiet cafés in Westlands' " +
        "or 'a hike for a family on Saturday'. The query is parsed for category, Nairobi neighbourhood (Westlands, Kilimani, " +
        "Karen, CBD and others) and mood; the optional fields override category and mood. A neighbourhood named in the query " +
        "sets the search point. Returns ranked places with the reasons each matched, including straight-line distance. " +
        "Fields a place has no data for (price, rating, mood) are left out rather than guessed.",
      inputSchema: {
        query: z.string().min(1).describe("What the person is looking for, in their own words."),
        category: z
          .string()
          .optional()
          .describe("Place type, e.g. cafe, restaurant, park, trail, museum, cultural, market, viewpoint."),
        mood: z
          .string()
          .optional()
          .describe("Mood, e.g. peaceful, adventurous, curious, romantic, social, family, local-culture."),
        companions: z.enum(["solo", "couple", "friends", "family"]).optional().describe("Who is going."),
        budget_max_kes: z.number().int().positive().optional().describe("Maximum spend per person in KES."),
        time_available_minutes: z.number().int().positive().optional().describe("How long they have, in minutes."),
        near: z
          .object({ lat: z.number().min(-90).max(90), lon: z.number().min(-180).max(180) })
          .optional()
          .describe(
            "Rank by distance from this point, e.g. the person's location. Defaults to central Nairobi. " +
              "A neighbourhood named in the query takes precedence.",
          ),
        limit: z.number().int().min(1).max(20).default(8).describe("How many places to return."),
      },
      annotations: { title: "Search places", ...READ_ONLY },
    },
    async (args) =>
      run(async () => {
        const body = {
          q: args.query,
          category: args.category,
          mood: args.mood,
          companions: args.companions,
          budget_max: args.budget_max_kes,
          time_available_minutes: args.time_available_minutes,
          latitude: args.near?.lat,
          longitude: args.near?.lon,
          limit: args.limit,
        };
        const data = await kijijiFetch<{ parsed_intent?: Record<string, unknown>; places: SearchResult[] }>(
          "/api/search",
          { method: "POST", body: JSON.stringify(body) },
        );
        const intent = data.parsed_intent ?? {};
        return {
          understood_as: Object.fromEntries(
            ["category", "mood", "keywords", "budget_max", "time_available_minutes"]
              .filter((k) => intent[k] != null && intent[k] !== "" && !(Array.isArray(intent[k]) && !(intent[k] as []).length))
              .map((k) => [k, intent[k]]),
          ),
          count: data.places.length,
          places: data.places.map((r) => ({ ...compactPlace(r.place), why: r.match_reasons })),
        };
      }),
  );

  server.registerTool(
    "get_place",
    {
      title: "Get place details",
      description:
        "Full details for one place: story, highlights, tips, opening hours, data sources and nearby places. " +
        "Pass the `ref` from search_places or list_featured_places.",
      inputSchema: {
        ref: z.string().min(1).describe("The place's ref, e.g. 'manual_bootstrap:artcaffe-westlands', a numeric id, or a slug."),
      },
      annotations: { title: "Get place details", ...READ_ONLY },
    },
    async ({ ref }) =>
      run(async () => detailedPlace(await kijijiFetch<Place>(`/api/places/${encodeURIComponent(ref)}`))),
  );

  server.registerTool(
    "list_featured_places",
    {
      title: "List trending places or hidden gems",
      description: "Kijiji's current trending places, or its hidden gems: lesser-known spots worth the trip.",
      inputSchema: {
        kind: z.enum(["trending", "hidden_gem"]).describe("Which list."),
        limit: z.number().int().min(1).max(24).default(8),
      },
      annotations: { title: "Featured places", ...READ_ONLY },
    },
    async ({ kind, limit }) =>
      run(async () => {
        const data = await kijijiFetch<{ places: Place[] }>(`/api/places?${kind}=true&per_page=${limit}`);
        return { kind, count: data.places.length, places: data.places.slice(0, limit).map(compactPlace) };
      }),
  );

  server.registerTool(
    "list_guides",
    {
      title: "List local guides",
      description: "Local guides available through Kijiji, with specialties, languages, rating and hourly rate in KES.",
      inputSchema: {
        specialty: z.string().optional().describe("Filter by specialty, e.g. Nature, Hiking, Culture, Food, Markets."),
      },
      annotations: { title: "List guides", ...READ_ONLY },
    },
    async ({ specialty }) =>
      run(async () => {
        const qs = specialty ? `?specialty=${encodeURIComponent(specialty)}` : "";
        const data = await kijijiFetch<{ guides: Guide[] }>(`/api/guides${qs}`);
        return {
          count: data.guides.length,
          guides: data.guides.map((g) => ({
            id: g.id,
            name: g.name,
            bio: g.bio,
            specialties: g.specialties,
            languages: g.languages,
            rate_kes_per_hour: g.price_per_hour,
            rating: g.rating,
            reviews: g.review_count,
          })),
        };
      }),
  );

  server.registerTool(
    "get_weather",
    {
      title: "Current weather",
      description: "Current weather in Nairobi (or at a point), useful for choosing indoor or outdoor plans.",
      inputSchema: {
        lat: z.number().min(-90).max(90).optional(),
        lon: z.number().min(-180).max(180).optional(),
      },
      annotations: { title: "Weather", ...READ_ONLY },
    },
    async ({ lat, lon }) =>
      run(async () => {
        const qs = lat != null && lon != null ? `?lat=${lat}&lon=${lon}` : "";
        return kijijiFetch(`/api/weather${qs}`);
      }),
  );

  return server;
}
