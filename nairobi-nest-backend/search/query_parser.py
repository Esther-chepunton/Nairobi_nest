import re
from typing import Any, Dict, List, Optional, Tuple

from ingestion.config_loader import load_taxonomy_config


def match_area(text: str, taxonomy: Dict[str, Any]) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Find a named Nairobi neighbourhood in the query, as a whole word or phrase.

    The longest match wins, so "spring valley" beats a shorter name inside it.
    """
    best = None
    for name, geo in (taxonomy.get("intent_areas") or {}).items():
        for label in [name, *(geo.get("aliases") or [])]:
            if re.search(rf"(?<![a-z']){re.escape(label.lower())}(?![a-z'])", text):
                if best is None or len(label) > best[0]:
                    best = (len(label), name, geo)
    return (best[1], best[2]) if best else None


def parse_query(q: str, intent: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    intent = intent or {}
    taxonomy = load_taxonomy_config()
    text = (q or "").strip().lower()
    parsed = {
        "q": q or "",
        "category": intent.get("category") or "",
        "mood": intent.get("mood") or "",
        "budget_max": intent.get("budget_max"),
        "time_available_minutes": intent.get("time_available_minutes"),
        "companions": intent.get("companions") or "",
        "latitude": intent.get("latitude"),
        "longitude": intent.get("longitude"),
        "radius_km": 50,
        "keywords": [],
    }

    area = match_area(text, taxonomy)
    if area:
        # A named neighbourhood is where they want to go, so it replaces the visitor's location
        # as the search point (search routes apply this over any point the caller sent).
        name, geo = area
        parsed["area"] = name
        parsed["latitude"] = geo["latitude"]
        parsed["longitude"] = geo["longitude"]
        parsed["radius_km"] = geo.get("radius_km", 3)
    elif "nairobi" in text:
        geo = (taxonomy.get("intent_geo") or {}).get("nairobi", {})
        if parsed["latitude"] is None or parsed["longitude"] is None:
            # City-wide: the CBD is a reference point, not the visitor's location.
            parsed["latitude"] = geo.get("latitude")
            parsed["longitude"] = geo.get("longitude")
            parsed["city_wide"] = True
        parsed["radius_km"] = geo.get("radius_km", 50)

    for cat, cfg in (taxonomy.get("categories") or {}).items():
        for kw in cfg.get("keywords") or []:
            if kw in text:
                parsed["category"] = parsed["category"] or cat
                parsed["keywords"].append(kw)

    for mood, keywords in (taxonomy.get("mood_keywords") or {}).items():
        if any(kw in text for kw in keywords):
            parsed["mood"] = parsed["mood"] or mood

    stopwords = {"near", "the", "a", "an", "in", "at", "for", "and", "or", "nairobi", "kenya"}
    tokens = [t for t in re.findall(r"[a-z0-9]+", text) if t not in stopwords and len(t) > 2]
    parsed["keywords"].extend(tokens)
    parsed["keywords"] = list(dict.fromkeys(parsed["keywords"]))
    return parsed
