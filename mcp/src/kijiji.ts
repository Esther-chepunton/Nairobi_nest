// Thin client for the Kijiji Flask API (nairobi-nest-backend). Read-only endpoints only.

const DEFAULT_TIMEOUT_MS = 75_000; // Render's free tier can take 30-60 s to wake up.

export function apiBaseUrl(): string {
  return (process.env.KIJIJI_API_URL || "http://localhost:10000").replace(/\/+$/, "");
}

export class KijijiApiError extends Error {}

export async function kijijiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = `${apiBaseUrl()}${path}`;
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: { accept: "application/json", "content-type": "application/json", ...init.headers },
      signal: AbortSignal.timeout(Number(process.env.KIJIJI_TIMEOUT_MS) || DEFAULT_TIMEOUT_MS),
    });
  } catch (err) {
    const reason = err instanceof Error && err.name === "TimeoutError" ? "timed out" : "could not be reached";
    throw new KijijiApiError(
      `The Kijiji API ${reason} (${apiBaseUrl()}). If it is hosted on a free tier it may be waking up; try again in a minute.`,
    );
  }
  if (res.status === 404) throw new KijijiApiError("Not found in Kijiji.");
  if (!res.ok) throw new KijijiApiError(`The Kijiji API returned HTTP ${res.status}.`);
  return (await res.json()) as T;
}

// Shapes returned by the API (only the fields this server uses).
export interface Place {
  id?: number | null;
  place_key?: string | null;
  slug?: string | null;
  name?: string;
  category?: string | null;
  description?: string | null;
  story?: string | null;
  location_name?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  price_min?: number | null;
  price_max?: number | null;
  duration_minutes?: number | null;
  best_time?: string | null;
  opening_hours?: Record<string, unknown>;
  moods?: string[];
  companions?: string[];
  tags?: string[];
  highlights?: string[];
  tips?: string[];
  rating?: number | null;
  is_hidden_gem?: boolean;
  is_trending?: boolean;
  difficulty?: string | null;
  travel_time_from_nairobi?: string | null;
  google_maps_url?: string | null;
  image?: string;
  image_credit?: { text?: string; url?: string; kind?: string };
  sources?: { source_name?: string; source_url?: string; attribution_text?: string }[];
  nearby?: Place[];
}

export interface SearchResult {
  place: Place;
  score?: number;
  match_reasons?: string[];
}

export interface Guide {
  id: number;
  name: string;
  bio?: string;
  specialties?: string[];
  languages?: string[];
  price_per_hour?: number;
  rating?: number;
  review_count?: number;
}

// Trim payloads to what a model needs, so results stay small.
function priceLabel(p: Place): string | undefined {
  // 0-0 is how the catalog stores "no price data" (most OpenStreetMap places), not "free".
  if (!p.price_min && !p.price_max) return undefined;
  if (p.price_min === p.price_max || p.price_max == null) return `KES ${p.price_min}`;
  return `KES ${p.price_min ?? 0}-${p.price_max}`;
}

export function compactPlace(p: Place) {
  return dropEmpty({
    ref: p.place_key || (p.id != null ? String(p.id) : p.slug),
    name: p.name,
    category: p.category,
    location: p.location_name,
    summary: p.description,
    price: priceLabel(p),
    rating: p.rating,
    moods: p.moods,
    good_for: p.companions,
    duration_minutes: p.duration_minutes,
    best_time: p.best_time,
    hidden_gem: p.is_hidden_gem || undefined,
    trending: p.is_trending || undefined,
    maps: p.google_maps_url,
  });
}

export function detailedPlace(p: Place) {
  return dropEmpty({
    ...compactPlace(p),
    story: p.story,
    highlights: p.highlights,
    tips: p.tips,
    tags: p.tags,
    difficulty: p.difficulty,
    travel_time: p.travel_time_from_nairobi,
    opening_hours: p.opening_hours && Object.keys(p.opening_hours).length ? p.opening_hours : undefined,
    coordinates: p.latitude != null && p.longitude != null ? { lat: p.latitude, lon: p.longitude } : undefined,
    image: p.image,
    // e.g. "Photo: Ninaras, CC BY 4.0, via Wikimedia Commons", or "Logo: ..." for a chain
    image_credit: p.image_credit?.text,
    image_source: p.image_credit?.url,
    sources: p.sources?.map((s) => dropEmpty({ name: s.source_name, url: s.source_url, attribution: s.attribution_text })),
    nearby: p.nearby?.map((n) => dropEmpty({ ref: n.place_key || n.id, name: n.name, category: n.category })),
  });
}

function dropEmpty<T extends Record<string, unknown>>(obj: T): Partial<T> {
  return Object.fromEntries(
    Object.entries(obj).filter(([, v]) => v != null && v !== "" && !(Array.isArray(v) && v.length === 0)),
  ) as Partial<T>;
}
