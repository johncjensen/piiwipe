"""Resolve playbook value_from keys against a profile's identifiers."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from app.models.enums import IdentifierKind
from app.models.tables import Profile, ProfileIdentifier
from app.services.crypto_pii import decrypt_value_json


def load_profile_context(session: Session, profile_id: str) -> dict[str, Any]:
    profile = session.get(Profile, profile_id)
    if not profile:
        raise ValueError(f"Profile not found: {profile_id}")

    identifiers = list(
        session.exec(
            select(ProfileIdentifier).where(ProfileIdentifier.profile_id == profile_id)
        ).all()
    )

    ctx: dict[str, Any] = {
        "display_name": profile.display_name,
        "profile_id": profile.id,
    }

    def first(kind: IdentifierKind) -> dict[str, Any] | None:
        for i in identifiers:
            if i.kind == kind:
                return decrypt_value_json(i.value_json)
        return None

    full = first(IdentifierKind.full_name) or {}
    ctx["full_name"] = full.get("value") or profile.display_name
    # Split name for forms that want first/last
    parts = str(ctx["full_name"]).split()
    ctx["first_name"] = parts[0] if parts else ""
    ctx["last_name"] = " ".join(parts[1:]) if len(parts) > 1 else ""

    email = first(IdentifierKind.email) or {}
    ctx["email"] = email.get("value") or ""

    phone = first(IdentifierKind.phone) or {}
    ctx["phone"] = phone.get("value") or phone.get("e164") or ""

    addr = None
    for i in identifiers:
        if i.kind == IdentifierKind.address and i.is_current:
            addr = decrypt_value_json(i.value_json)
            break
    if addr is None:
        addr = first(IdentifierKind.address)
    addr = addr or {}
    ctx["street"] = addr.get("street") or addr.get("line1") or ""
    ctx["city"] = addr.get("city") or ""
    # state / province (US states and Canadian provinces both use 2-letter codes)
    ctx["state"] = addr.get("state") or addr.get("province") or ""
    ctx["province"] = ctx["state"]
    ctx["zip"] = addr.get("zip") or addr.get("postal") or ""
    ctx["postal"] = ctx["zip"]
    ctx["country"] = (addr.get("country") or "US").strip().upper()
    if ctx["country"] in ("USA", "UNITED STATES"):
        ctx["country"] = "US"
    if ctx["country"] in ("CAN", "CANADA"):
        ctx["country"] = "CA"
    ctx["address"] = ", ".join(
        p for p in [ctx["street"], ctx["city"], ctx["state"], ctx["zip"], ctx["country"]] if p
    )

    markets: list[str] = []
    for i in identifiers:
        if i.kind != IdentifierKind.address:
            continue
        v = decrypt_value_json(i.value_json) or {}
        c = (v.get("country") or "").strip().upper()
        if c in ("USA", "UNITED STATES"):
            c = "US"
        if c in ("CAN", "CANADA"):
            c = "CA"
        if len(c) == 2 and c not in markets:
            markets.append(c)
    ctx["markets"] = markets

    dob = first(IdentifierKind.dob) or {}
    ctx["dob"] = dob.get("value") or ""

    aliases = [
        (i.value_json or {}).get("value", "")
        for i in identifiers
        if i.kind == IdentifierKind.alias
    ]
    ctx["aliases"] = [a for a in aliases if a]
    ctx["alias"] = ctx["aliases"][0] if ctx["aliases"] else ""

    # Flat list for matchers
    ctx["_identifiers"] = identifiers
    return ctx


def resolve_value(step: dict[str, Any], ctx: dict[str, Any]) -> str:
    if "value" in step and step["value"] is not None:
        return str(step["value"])
    key = step.get("value_from")
    if not key:
        return ""
    val = ctx.get(key)
    if val is None:
        return ""
    return str(val)
