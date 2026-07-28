from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.config import get_settings
from app.services.geocode import autocomplete

router = APIRouter(prefix="/geo", tags=["geo"])


class AddressSuggestion(BaseModel):
    label: str
    street: str
    city: str
    state: str
    zip: str
    country: str
    lat: str | None = None
    lon: str | None = None
    house_number: str = ""
    road: str = ""


class AutocompleteResponse(BaseModel):
    query: str
    enabled: bool
    provider: str
    results: list[AddressSuggestion]


@router.get("/autocomplete", response_model=AutocompleteResponse)
async def address_autocomplete(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=5, ge=1, le=10),
    countries: str | None = Query(
        default=None,
        description="Comma-separated ISO country codes (e.g. us,ca). Overrides server default.",
        max_length=64,
    ),
) -> AutocompleteResponse:
    """Free address suggestions (OpenStreetMap Nominatim via server proxy)."""
    settings = get_settings()
    if not settings.geocode_enabled:
        return AutocompleteResponse(
            query=q,
            enabled=False,
            provider="none",
            results=[],
        )
    raw = await autocomplete(q, limit=limit, country_codes=countries)
    return AutocompleteResponse(
        query=q,
        enabled=True,
        provider="nominatim",
        results=[AddressSuggestion(**r) for r in raw],
    )
