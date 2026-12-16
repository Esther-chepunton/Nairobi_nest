/** Stable place identity helpers (source_name:source_id). */

function isValidImageUrl(url) {
  return typeof url === "string" && url.trim().length > 0 && /^https?:\/\//i.test(url.trim());
}

/** First usable image URL for the place, or null when it has no photo. */
export function getPlacePhoto(place) {
  if (!place) return null;
  const candidates = [
    place.image,
    ...(Array.isArray(place.images) ? place.images : []),
    place.image_url,
  ];
  for (const url of candidates) {
    if (isValidImageUrl(url)) return url.trim();
  }
  return null;
}

/**
 * Price label, or null when the catalog has no price for the place: 0-0 means unknown
 * (most OpenStreetMap places), while 0-N means free to enter.
 * range: "KSh 500–1500" instead of "From KSh 500".
 */
export function getPriceLabel(place, copy, { range = false } = {}) {
  if (!place) return null;
  const { price_min: min, price_max: max } = place;
  if (min) {
    if (!range) return copy.priceFrom(min);
    return `KSh ${min.toLocaleString()}${max > min ? `–${max.toLocaleString()}` : ""}`;
  }
  if (max) return copy.priceFree;
  return null;
}

export function getPlaceKey(place) {
  if (!place) return null;
  if (place.place_key) return place.place_key;
  if (place.source_name && place.source_id) {
    return `${String(place.source_name).toLowerCase()}:${place.source_id}`;
  }
  const src = place.sources?.[0];
  if (src?.source_name && src?.source_id) {
    return `${String(src.source_name).toLowerCase()}:${src.source_id}`;
  }
  if (place.slug) return `manual_bootstrap:${place.slug}`;
  if (place.id != null) return String(place.id);
  return null;
}

/** Path segment for /places/:ref — encodes place_key colons safely. */
export function placePath(placeOrKey) {
  const key =
    typeof placeOrKey === "string" || typeof placeOrKey === "number"
      ? String(placeOrKey)
      : getPlaceKey(placeOrKey);
  if (!key) return "/discover";
  return `/places/${encodeURIComponent(key)}`;
}
