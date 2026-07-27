"""Free address autocomplete via OpenStreetMap Nominatim (no API key).

Queries leave the host only when the user types an address. Rate-limited
to respect Nominatim usage policy (~1 req/sec). Override base URL to use
a self-hosted Nominatim if desired.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger("piiwipe.geocode")

_lock = asyncio.Lock()
_last_request_at = 0.0
_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL_SEC = 300.0
_MIN_INTERVAL_SEC = 1.05  # Nominatim public policy


def _us_state_code(addr: dict[str, Any]) -> str:
    """Best-effort 2-letter state from Nominatim address details."""
    iso = addr.get("ISO3166-2-lvl4") or addr.get("ISO3166-2-lvl6") or ""
    if isinstance(iso, str) and "-" in iso:
        part = iso.split("-", 1)[-1].upper()
        if len(part) == 2:
            return part
    state = (addr.get("state") or "").strip()
    # Common US abbreviations when Nominatim returns full name
    aliases = {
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
    if len(state) == 2:
        return state.upper()
    return aliases.get(state.lower(), state[:2].upper() if len(state) >= 2 else state)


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
    city = (
        addr.get("city")
        or addr.get("town")
        or addr.get("village")
        or addr.get("hamlet")
        or addr.get("municipality")
        or addr.get("county")
        or ""
    ).strip()
    state = _us_state_code(addr)
    postal = (addr.get("postcode") or "").strip()
    # ZIP+4 → 5-digit for US forms
    if "-" in postal:
        postal = postal.split("-", 1)[0]
    country = (addr.get("country_code") or addr.get("country") or "").strip().upper()
    if len(country) > 2:
        country = "US" if "united states" in country.lower() else country[:2].upper()
    if country == "USA":
        country = "US"

    label = (item.get("display_name") or "").strip()
    return {
        "label": label,
        "street": street,
        "city": city,
        "state": state,
        "zip": postal,
        "country": country or "US",
        "lat": item.get("lat"),
        "lon": item.get("lon"),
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
    codes = (country_codes or settings.geocode_country_codes or "").strip()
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
            params["countrycodes"] = codes.replace(" ", "")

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
