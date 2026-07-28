"""Free address autocomplete via OpenStreetMap Nominatim (no API key).

Queries leave the host only when the user types an address. Rate-limited
to respect Nominatim usage policy (~1 req/sec). Override base URL to use
a self-hosted Nominatim if desired.

Supports US states and Canadian provinces/territories (first-class markets).
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any

import httpx

from app.config import get_settings
from app.services.markets import normalize_country_code

logger = logging.getLogger("piiwipe.geocode")

_lock = asyncio.Lock()
_last_request_at = 0.0
_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL_SEC = 300.0
_MIN_INTERVAL_SEC = 1.05  # Nominatim public policy

_US_STATE_ALIASES = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
}

_CA_PROVINCE_ALIASES = {
    "alberta": "AB",
    "british columbia": "BC",
    "manitoba": "MB",
    "new brunswick": "NB",
    "newfoundland and labrador": "NL",
    "newfoundland": "NL",
    "northwest territories": "NT",
    "nova scotia": "NS",
    "nunavut": "NU",
    "ontario": "ON",
    "prince edward island": "PE",
    "quebec": "QC",
    "québec": "QC",
    "saskatchewan": "SK",
    "yukon": "YT",
    "yukon territory": "YT",
}


def _region_code(addr: dict[str, Any], country: str) -> str:
    """Best-effort 2-letter state/province from Nominatim address details."""
    iso = addr.get("ISO3166-2-lvl4") or addr.get("ISO3166-2-lvl6") or ""
    if isinstance(iso, str) and "-" in iso:
        part = iso.split("-", 1)[-1].upper()
        if len(part) == 2:
            return part
    state = (addr.get("state") or addr.get("province") or "").strip()
    if len(state) == 2:
        return state.upper()
    key = state.lower()
    if country == "CA":
        return _CA_PROVINCE_ALIASES.get(key, state[:2].upper() if len(state) >= 2 else state)
    if country == "US":
        return _US_STATE_ALIASES.get(key, state[:2].upper() if len(state) >= 2 else state)
    # Prefer either alias table for ambiguous/unknown country
    return (
        _US_STATE_ALIASES.get(key)
        or _CA_PROVINCE_ALIASES.get(key)
        or (state[:2].upper() if len(state) >= 2 else state)
    )


def _normalize_postal(postal: str, country: str) -> str:
    postal = (postal or "").strip().upper()
    if not postal:
        return ""
    if country == "US" and "-" in postal:
        # ZIP+4 → 5-digit for US forms
        return postal.split("-", 1)[0]
    if country == "CA":
        # Normalize Canadian postal codes to "A1A 1A1"
        compact = postal.replace(" ", "")
        if len(compact) == 6 and compact[:3].isalnum() and compact[3:].isalnum():
            return f"{compact[:3]} {compact[3:]}"
        return postal
    return postal


def _clean_locality_name(name: str) -> str:
    """Turn rural electoral labels into the place people actually use.

    Nominatim often returns BC/unorganized areas as:
      "Area D (Roberts Creek)" → "Roberts Creek"
    """
    name = (name or "").strip()
    if not name:
        return ""
    # Area A (Foo), Electoral Area D (Bar), etc.
    m = re.match(
        r"^(?:Electoral\s+)?Area\s+[A-Z0-9]+\s*\(([^)]+)\)\s*$",
        name,
        flags=re.IGNORECASE,
    )
    if m:
        return m.group(1).strip()
    return name


def _is_regional_admin(name: str) -> bool:
    """True for regional districts / counties that should not be the 'city' field."""
    n = (name or "").lower()
    if not n:
        return True
    needles = (
        "regional district",
        "regional municipality",
        "district municipality",
        "county",
        "census division",
        "united counties",
        "region of ",
    )
    return any(x in n for x in needles)


def _city_from_addr(addr: dict[str, Any]) -> str:
    """Pick a human-usable city/locality; prefer real towns over admin areas."""
    # Prefer concrete settlements first (never use county as primary)
    preferred_keys = (
        "city",
        "town",
        "village",
        "hamlet",
        "suburb",
        "neighbourhood",
        "neighborhood",
        "locality",
        "city_district",
    )
    for key in preferred_keys:
        raw = (addr.get(key) or "").strip()
        cleaned = _clean_locality_name(raw)
        if cleaned and not _is_regional_admin(cleaned):
            return cleaned

    # Municipality often holds "Area D (Roberts Creek)" in rural BC
    for key in ("municipality", "county", "state_district"):
        raw = (addr.get(key) or "").strip()
        cleaned = _clean_locality_name(raw)
        if cleaned and not _is_regional_admin(cleaned):
            return cleaned

    # Last resort: regional admin name (better than empty)
    for key in ("municipality", "county", "state_district"):
        raw = (addr.get(key) or "").strip()
        if raw:
            return _clean_locality_name(raw)
    return ""


def normalize_result(item: dict[str, Any]) -> dict[str, Any]:
    addr = item.get("address") or {}
    house = (addr.get("house_number") or "").strip()
    road = (
        addr.get("road")
        or addr.get("pedestrian")
        or addr.get("residential")
        or addr.get("path")
        or ""
    ).strip()
    street = f"{house} {road}".strip() if house or road else ""
    country = normalize_country_code(addr.get("country_code") or addr.get("country")) or "US"
    city = _city_from_addr(addr)
    state = _region_code(addr, country)
    postal = _normalize_postal(addr.get("postcode") or "", country)

    label = (item.get("display_name") or "").strip()
    return {
        "label": label,
        "street": street,
        "city": city,
        "state": state,
        "zip": postal,
        "country": country,
        "lat": item.get("lat"),
        "lon": item.get("lon"),
        # Exposed so the UI can merge a typed house number when Nominatim
        # only matched the road (common for rural CA addresses).
        "house_number": house,
        "road": road,
    }


async def autocomplete(
    query: str,
    *,
    limit: int = 5,
    country_codes: str | None = None,
) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.geocode_enabled:
        return []

    q = (query or "").strip()
    if len(q) < 3:
        return []

    limit = max(1, min(limit, 10))
    codes = (country_codes if country_codes is not None else settings.geocode_country_codes) or ""
    codes = codes.strip()
    cache_key = f"{q.lower()}|{limit}|{codes}"

    now = time.monotonic()
    cached = _cache.get(cache_key)
    if cached and now - cached[0] < _CACHE_TTL_SEC:
        return cached[1]

    async with _lock:
        # Re-check cache under lock
        cached = _cache.get(cache_key)
        now = time.monotonic()
        if cached and now - cached[0] < _CACHE_TTL_SEC:
            return cached[1]

        global _last_request_at
        wait = _MIN_INTERVAL_SEC - (time.monotonic() - _last_request_at)
        if wait > 0:
            await asyncio.sleep(wait)

        base = settings.nominatim_url.rstrip("/")
        params: dict[str, Any] = {
            "q": q,
            "format": "json",
            "addressdetails": 1,
            "limit": limit,
        }
        if codes:
            params["countrycodes"] = codes.replace(" ", "").lower()

        headers = {
            "User-Agent": settings.geocode_user_agent,
            "Accept": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(f"{base}/search", params=params, headers=headers)
                _last_request_at = time.monotonic()
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Geocode autocomplete failed: %s", exc)
            return []

        if not isinstance(data, list):
            return []

        results = [normalize_result(item) for item in data if isinstance(item, dict)]
        results = [r for r in results if r.get("label")]
        _cache[cache_key] = (time.monotonic(), results)
        # Bound cache size
        if len(_cache) > 200:
            oldest = sorted(_cache.items(), key=lambda kv: kv[1][0])[:50]
            for k, _ in oldest:
                _cache.pop(k, None)
        return results
