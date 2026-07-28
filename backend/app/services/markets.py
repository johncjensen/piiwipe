"""US / Canada market matching for profiles vs broker playbooks.

A profile's markets are derived from all address identifiers (current + past).
A broker's markets come from playbook `countries` (ISO codes). Empty broker
markets means "all markets" (utility brokers). Empty profile markets means
scan every enabled broker (no address yet).
"""

from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from app.models.enums import IdentifierKind
from app.models.tables import Broker, ProfileIdentifier
from app.services.crypto_pii import decrypt_value_json

# Markets Piiwipe first-class supports in the UI and curated playbooks.
SUPPORTED_MARKETS = ("US", "CA")


def normalize_country_code(raw: str | None) -> str | None:
    if not raw:
        return None
    c = str(raw).strip().upper()
    aliases = {
        "USA": "US",
        "UNITED STATES": "US",
        "UNITED STATES OF AMERICA": "US",
        "CAN": "CA",
        "CANADA": "CA",
    }
    c = aliases.get(c, c)
    if len(c) > 2:
        c = c[:2]
    return c if len(c) == 2 else None


def profile_market_countries(session: Session, profile_id: str) -> set[str]:
    """ISO country codes from every address on the profile."""
    rows = list(
        session.exec(
            select(ProfileIdentifier).where(ProfileIdentifier.profile_id == profile_id)
        ).all()
    )
    codes: set[str] = set()
    for row in rows:
        if row.kind != IdentifierKind.address:
            continue
        value = decrypt_value_json(row.value_json) or {}
        code = normalize_country_code(value.get("country"))
        if code:
            codes.add(code)
    return codes


def broker_market_countries(broker: Broker | Any) -> set[str]:
    """Markets a broker covers. Empty set = all markets."""
    raw = getattr(broker, "countries_json", None)
    if raw is None:
        raw = getattr(broker, "countries", None)
    if not raw:
        return set()
    out: set[str] = set()
    for item in raw:
        code = normalize_country_code(str(item))
        if code:
            out.add(code)
    return out


def broker_matches_profile(
    broker: Broker | Any,
    profile_countries: set[str],
) -> bool:
    """True if this broker should be scanned for a profile with these markets."""
    broker_set = broker_market_countries(broker)
    if not broker_set:
        return True
    if not profile_countries:
        return True
    return bool(broker_set & profile_countries)
