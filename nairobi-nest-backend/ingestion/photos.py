"""Free, credited photos for places, from OpenStreetMap tags, Wikidata, Wikipedia and Commons.

A place's photo is found through its own tags, in order of how likely it is to show
the place itself:

    wikimedia_commons=File:...   a Commons file chosen for this place (or a Category: of them)
    image=...                    a photo linked from the OSM entry
    wikidata=Q...                the place's Wikidata image (P18)
    wikipedia=en:Title           the lead image of its Wikipedia article
    brand:wikidata=Q...          the chain's logo (P154) only: a brand's photo (P18) is some
                                 other branch, often abroad, so it would misrepresent this one

Ingestion never calls the network for this. Lookups that need Wikimedia's APIs are
resolved by scripts/record_photos.py into data/demo_photos.json, and normalisation
reads that file. Commons files and plain image links still work without it, with less
credit detail.

Each photo is a dict:
    url        image to show (a Commons thumbnail where possible)
    page_url   where the credit links to (the Commons file page, or the source)
    author     photographer or uploader, when known
    license    e.g. "CC BY-SA 4.0", when known
    source     "Wikimedia Commons" (also for Wikidata and Wikipedia images), or
               "OpenStreetMap" for a plain image link
    kind       "place"; "brand" for a chain's logo rather than this branch; "area" for a
               curated photo of the neighbourhood rather than the place (seed data only)
"""

from __future__ import annotations

import html
import json
import os
import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import quote, unquote

PHOTOS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "demo_photos.json"
)
THUMB_WIDTH = 960
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
IMAGE_EXT = re.compile(r"\.(jpe?g|png|webp|gif)(\?|$)", re.I)


# --- Keys: which lookups a place's tags allow ---------------------------------

def _commons_file(value: str) -> Optional[str]:
    """'File:X.jpg', a Commons file page URL or an upload URL -> 'X.jpg'."""
    value = (value or "").strip()
    if not value:
        return None
    if value.lower().startswith("file:"):
        return value[5:].strip() or None
    m = re.search(r"commons\.wikimedia\.org/wiki/(?:File|Special:FilePath):([^?#]+)", value, re.I)
    if m:
        return unquote(m.group(1)).replace("_", " ")
    m = re.search(r"upload\.wikimedia\.org/wikipedia/commons/(?:thumb/)?[0-9a-f]/[0-9a-f]{2}/([^/?#]+)", value)
    if m:
        return unquote(m.group(1)).replace("_", " ")
    return None


def photo_keys(tags: Dict[str, Any]) -> List[str]:
    """Lookup keys for an OSM element's tags, best first."""
    keys: List[str] = []
    commons_tag = (tags.get("wikimedia_commons") or "").strip()
    commons = _commons_file(commons_tag)
    if commons:
        keys.append(f"commons:{commons}")
    elif commons_tag.lower().startswith("category:"):
        # Sometimes a whole category ("Category:Fort Jesus"), sometimes with its URL pasted in.
        cat = commons_tag.rsplit("Category:", 1)[-1].replace("_", " ").strip()
        if cat:
            keys.append(f"commonscat:{unquote(cat)}")
    image = (tags.get("image") or "").strip()
    if image:
        f = _commons_file(image)
        if f:
            keys.append(f"commons:{f}")
        elif image.startswith("https://") and IMAGE_EXT.search(image):
            keys.append(f"url:{image}")
    qid = (tags.get("wikidata") or "").strip()
    if re.fullmatch(r"Q\d+", qid):
        keys.append(f"wikidata:{qid}")
    wiki = (tags.get("wikipedia") or "").strip()
    if ":" in wiki:
        lang, title = wiki.split(":", 1)
        if re.fullmatch(r"[a-z-]{2,12}", lang) and title.strip():
            keys.append(f"wikipedia:{lang}:{title.strip()}")
    brand = (tags.get("brand:wikidata") or "").strip()
    if re.fullmatch(r"Q\d+", brand):
        keys.append(f"brand:{brand}")
    return list(dict.fromkeys(keys))


# --- Reading recorded results --------------------------------------------------

@lru_cache(maxsize=1)
def _recorded() -> Dict[str, Optional[dict]]:
    if not os.path.exists(PHOTOS_PATH):
        return {}
    with open(PHOTOS_PATH, encoding="utf-8") as fh:
        return json.load(fh).get("photos", {})


def _commons_fallback(filename: str) -> dict:
    """A Commons file not in the recording: show it, and credit the file page."""
    name = filename.replace(" ", "_")
    return {
        "url": f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(name)}?width={THUMB_WIDTH}",
        "page_url": f"https://commons.wikimedia.org/wiki/File:{quote(name)}",
        "author": None,
        "license": None,
        "source": "Wikimedia Commons",
        "kind": "place",
    }


def photo_for_key(key: str) -> Optional[dict]:
    recorded = _recorded()
    if key in recorded:
        return recorded[key]  # may be None: looked up, nothing usable
    kind, _, value = key.partition(":")
    if kind == "commons":
        return _commons_fallback(value)
    if kind == "url":
        return {
            "url": value,
            "page_url": value,
            "author": None,
            "license": None,
            "source": "OpenStreetMap",
            "kind": "place",
        }
    return None  # wikidata / wikipedia / brand / commonscat need the recorder


def credit_line(credit: Optional[dict]) -> str:
    """'Photo: Ninaras, CC BY 4.0, via Wikimedia Commons' (parts that are known)."""
    if not credit:
        return ""
    who = credit.get("author")
    lic = credit.get("license")
    src = credit.get("source")
    lead = {"brand": "Logo", "area": "Photo of the area"}.get(credit.get("kind"), "Photo")
    parts = [p for p in (who, lic) if p]
    body = ", ".join(parts)
    if src:
        body = f"{body}, via {src}" if body else f"via {src}"
    return f"{lead}: {body}" if body else ""


def photo_fields(photo: Optional[dict]) -> tuple:
    """A photo -> (images, image_credits) for a NormalizedPlaceDraft."""
    if not photo or not photo.get("url"):
        return [], {}
    credit = {k: v for k, v in photo.items() if k != "url"}
    return [photo["url"]], {photo["url"]: credit}


def photo_for_tags(tags: Dict[str, Any]) -> Optional[dict]:
    for key in photo_keys(tags):
        photo = photo_for_key(key)
        if photo and photo.get("url"):
            return photo
    return None


# --- Resolving keys over the network (scripts/record_photos.py only) -----------

def _chunks(items: List[str], size: int = 50) -> Iterable[List[str]]:
    for i in range(0, len(items), size):
        yield items[i:i + size]


def _plain(text: Optional[str]) -> Optional[str]:
    """Commons metadata is HTML; keep the readable text."""
    if not text:
        return None
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:200] or None


def _author(text: Optional[str]) -> Optional[str]:
    """Commons' Artist field is sometimes a sentence about the work, not a name: drop those."""
    text = _plain(text)
    if not text or len(text) > 80 or len(text.split()) > 8:
        return None
    return text


def resolve_commons(client, filenames: List[str]) -> Dict[str, Optional[dict]]:
    """Commons file name -> photo with thumbnail, author and licence."""
    out: Dict[str, Optional[dict]] = {}
    for batch in _chunks(sorted(set(filenames))):
        resp = client.get(COMMONS_API, params={
            "action": "query",
            "format": "json",
            "titles": "|".join(f"File:{f}" for f in batch),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": THUMB_WIDTH,
            "iiextmetadatafilter": "Artist|LicenseShortName|UsageTerms",
        }).json()
        query = resp.get("query", {})
        renamed = {n["to"]: n["from"] for n in query.get("normalized", [])}
        for page in query.get("pages", {}).values():
            asked = renamed.get(page.get("title"), page.get("title", ""))
            name = asked[5:] if asked.startswith("File:") else asked
            info = (page.get("imageinfo") or [None])[0]
            if not info:
                out[name] = None
                continue
            meta = info.get("extmetadata") or {}
            out[name] = {
                "url": info.get("thumburl") or info.get("url"),
                "page_url": info.get("descriptionurl"),
                "author": _author((meta.get("Artist") or {}).get("value")),
                "license": _plain((meta.get("LicenseShortName") or {}).get("value"))
                or _plain((meta.get("UsageTerms") or {}).get("value")),
                "source": "Wikimedia Commons",
                "kind": "place",
            }
    for f in filenames:
        out.setdefault(f, None)
    return out


def resolve_wikidata(client, qids: List[str], brand: bool = False) -> Dict[str, Optional[str]]:
    """Wikidata item -> Commons file name: its image (P18), or for a brand its logo (P154) only."""
    out: Dict[str, Optional[str]] = {}
    for batch in _chunks(sorted(set(qids))):
        resp = client.get(WIKIDATA_API, params={
            "action": "wbgetentities",
            "format": "json",
            "ids": "|".join(batch),
            "props": "claims",
        }).json()
        for qid, entity in (resp.get("entities") or {}).items():
            claims = entity.get("claims") or {}
            filename = None
            for prop in (("P154",) if brand else ("P18",)):
                for claim in claims.get(prop, []):
                    value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
                    if isinstance(value, str):
                        filename = value
                        break
                if filename:
                    break
            out[qid] = filename
    return out


def resolve_wikipedia(client, lang: str, titles: List[str]) -> Dict[str, Optional[str]]:
    """Wikipedia article -> Commons file name of its lead image (free images only)."""
    out: Dict[str, Optional[str]] = {}
    api = f"https://{lang}.wikipedia.org/w/api.php"
    for batch in _chunks(sorted(set(titles))):
        resp = client.get(api, params={
            "action": "query",
            "format": "json",
            "titles": "|".join(batch),
            "prop": "pageimages",
            "piprop": "name",
            "redirects": 1,
        }).json()
        query = resp.get("query", {})
        back: Dict[str, str] = {}
        for step in query.get("normalized", []) + query.get("redirects", []):
            back[step["to"]] = back.get(step["from"], step["from"])
        for page in query.get("pages", {}).values():
            title = page.get("title", "")
            out[back.get(title, title)] = page.get("pageimage")
    for t in titles:
        out.setdefault(t, None)
    return out


def resolve_category(client, category: str) -> Optional[str]:
    """Commons category -> its first photo's file name."""
    resp = client.get(COMMONS_API, params={
        "action": "query",
        "format": "json",
        "list": "categorymembers",
        "cmtitle": f"Category:{category}",
        "cmtype": "file",
        "cmlimit": 20,
    }).json()
    for member in resp.get("query", {}).get("categorymembers", []):
        title = member.get("title", "")
        if IMAGE_EXT.search(title):
            return title[5:] if title.startswith("File:") else title
    return None


def check_image_url(client, url: str) -> Optional[dict]:
    """A plain image link from OSM: keep it only if it still serves an image."""
    try:
        resp = client.session.get(url, timeout=20, stream=True, allow_redirects=True)
        ok = resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image/")
        resp.close()
    except Exception:
        ok = False
    return photo_for_key(f"url:{url}") if ok else None


def resolve_keys(client, keys: Iterable[str]) -> Dict[str, Optional[dict]]:
    """Resolve lookup keys to photos over the network: Wikimedia's APIs, and a check
    that plain image links still load."""
    keys = sorted(set(keys))
    files_for: Dict[str, Optional[str]] = {}
    out: Dict[str, Optional[dict]] = {}

    for k in keys:
        if k.startswith("url:"):
            out[k] = check_image_url(client, k.split(":", 1)[1])
        elif k.startswith("commonscat:"):
            files_for[k] = resolve_category(client, k.split(":", 1)[1])

    commons = [k.split(":", 1)[1] for k in keys if k.startswith("commons:")]
    for k in keys:
        if k.startswith("commons:"):
            files_for[k] = k.split(":", 1)[1]

    places = [k.split(":", 1)[1] for k in keys if k.startswith("wikidata:")]
    for qid, f in resolve_wikidata(client, places).items():
        files_for[f"wikidata:{qid}"] = f
    brands = [k.split(":", 1)[1] for k in keys if k.startswith("brand:")]
    for qid, f in resolve_wikidata(client, brands, brand=True).items():
        files_for[f"brand:{qid}"] = f

    by_lang: Dict[str, List[str]] = {}
    for k in keys:
        if k.startswith("wikipedia:"):
            _, lang, title = k.split(":", 2)
            by_lang.setdefault(lang, []).append(title)
    for lang, titles in by_lang.items():
        for title, f in resolve_wikipedia(client, lang, titles).items():
            files_for[f"wikipedia:{lang}:{title}"] = f

    wanted = [f for f in files_for.values() if f] + commons
    photos = resolve_commons(client, wanted) if wanted else {}

    for key, filename in files_for.items():
        photo = dict(photos[filename]) if filename and photos.get(filename) else None
        if photo and key.startswith("brand:"):
            photo["kind"] = "brand"
        out[key] = photo
    return out
