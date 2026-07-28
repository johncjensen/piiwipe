"""Generate legal opt-out / deletion request letters from Jinja2 templates."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlmodel import Session, select

from app.models.enums import IdentifierKind
from app.models.tables import Broker, Listing, Profile, ProfileIdentifier
from app.services.crypto_pii import decrypt_value_json

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "legal"

TEMPLATES = {
    "ccpa": {
        "id": "ccpa",
        "name": "CCPA / CPRA deletion request",
        "description": "California consumer deletion request (privacy department letter).",
        "filename": "ccpa.txt.j2",
        "legal_basis": "ccpa",
    },
    "pipeda": {
        "id": "pipeda",
        "name": "PIPEDA access & deletion request",
        "description": "Canadian federal privacy law letter (good default for Canadian residents).",
        "filename": "pipeda.txt.j2",
        "legal_basis": "pipeda",
    },
    "gdpr": {
        "id": "gdpr",
        "name": "GDPR access & erasure request",
        "description": "EU GDPR Articles 15 & 17 letter.",
        "filename": "gdpr.txt.j2",
        "legal_basis": "gdpr",
    },
    "generic": {
        "id": "generic",
        "name": "Generic opt-out / removal request",
        "description": "Site-policy style removal letter when no specific statute applies.",
        "filename": "generic.txt.j2",
        "legal_basis": "generic",
    },
}


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(enabled_extensions=()),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def list_templates() -> list[dict[str, str]]:
    return [
        {
            "id": t["id"],
            "name": t["name"],
            "description": t["description"],
            "legal_basis": t["legal_basis"],
        }
        for t in TEMPLATES.values()
    ]


def _format_address(value: dict[str, Any]) -> str:
    parts = [
        value.get("street") or value.get("line1"),
        value.get("city"),
        value.get("state"),
        value.get("zip") or value.get("postal"),
        value.get("country"),
    ]
    return ", ".join(str(p) for p in parts if p)


def _identifier_lines(identifiers: list[ProfileIdentifier]) -> list[str]:
    lines: list[str] = []
    for ident in identifiers:
        v = decrypt_value_json(ident.value_json)
        if ident.kind == IdentifierKind.full_name:
            lines.append(f"Full name: {v.get('value', '')}")
        elif ident.kind == IdentifierKind.alias:
            lines.append(f"Alias / former name: {v.get('value', '')}")
        elif ident.kind == IdentifierKind.email:
            lines.append(f"Email: {v.get('value', '')}")
        elif ident.kind == IdentifierKind.phone:
            lines.append(f"Phone: {v.get('value') or v.get('e164', '')}")
        elif ident.kind == IdentifierKind.address:
            label = "Current address" if ident.is_current else "Previous address"
            lines.append(f"{label}: {_format_address(v)}")
        elif ident.kind == IdentifierKind.dob:
            lines.append(f"Date of birth: {v.get('value', '')} (for verification only)")
        elif ident.kind == IdentifierKind.relative_name:
            lines.append(f"Relative: {v.get('value', '')}")
        elif ident.kind == IdentifierKind.username:
            lines.append(f"Username: {v.get('value', '')}")
        else:
            lines.append(f"{ident.kind}: {v}")
    return [ln for ln in lines if not ln.endswith(": ")]


def _pick_value(identifiers: list[ProfileIdentifier], kind: IdentifierKind) -> str | None:
    for ident in identifiers:
        if ident.kind == kind:
            v = decrypt_value_json(ident.value_json)
            if kind == IdentifierKind.phone:
                return str(v.get("value") or v.get("e164") or "") or None
            if kind == IdentifierKind.address:
                return _format_address(v) or None
            return str(v.get("value") or "") or None
    return None


def build_context(
    session: Session,
    *,
    profile_id: str,
    broker_id: str | None = None,
    listing_id: str | None = None,
    extra_notes: str | None = None,
) -> dict[str, Any]:
    profile = session.get(Profile, profile_id)
    if not profile:
        raise ValueError("Profile not found")

    identifiers = list(
        session.exec(
            select(ProfileIdentifier).where(ProfileIdentifier.profile_id == profile_id)
        ).all()
    )

    broker: Broker | None = None
    listing: Listing | None = None
    listing_url: str | None = None

    if listing_id:
        listing = session.get(Listing, listing_id)
        if not listing or listing.profile_id != profile_id:
            raise ValueError("Listing not found for profile")
        broker_id = listing.broker_id
        listing_url = listing.external_url

    if broker_id:
        broker = session.get(Broker, broker_id)

    full_name = _pick_value(identifiers, IdentifierKind.full_name) or profile.display_name
    contact_email = _pick_value(identifiers, IdentifierKind.email) or "[email on file]"
    contact_phone = _pick_value(identifiers, IdentifierKind.phone)
    current_address = None
    for ident in identifiers:
        if ident.kind == IdentifierKind.address and ident.is_current:
            current_address = _format_address(decrypt_value_json(ident.value_json))
            break
    if not current_address:
        current_address = _pick_value(identifiers, IdentifierKind.address)

    identity_lines = _identifier_lines(identifiers)
    if extra_notes:
        identity_lines.append(f"Notes: {extra_notes}")

    return {
        "today": datetime.now(timezone.utc).strftime("%B %d, %Y"),
        "full_name": full_name,
        "contact_email": contact_email,
        "contact_phone": contact_phone,
        "current_address": current_address,
        "identity_lines": identity_lines,
        "broker_name": broker.name if broker else (broker_id or "Data Broker"),
        "broker_website": broker.website_url if broker else None,
        "opt_out_url": broker.opt_out_url if broker else None,
        "listing_url": listing_url,
        "profile_display_name": profile.display_name,
    }


def render_letter(
    session: Session,
    *,
    template_id: str,
    profile_id: str,
    broker_id: str | None = None,
    listing_id: str | None = None,
    extra_notes: str | None = None,
) -> dict[str, Any]:
    meta = TEMPLATES.get(template_id)
    if not meta:
        raise ValueError(f"Unknown template: {template_id}")

    ctx = build_context(
        session,
        profile_id=profile_id,
        broker_id=broker_id,
        listing_id=listing_id,
        extra_notes=extra_notes,
    )
    body = _env().get_template(meta["filename"]).render(**ctx)
    subject = f"{meta['name']} — {ctx['full_name']} / {ctx['broker_name']}"
    return {
        "template_id": template_id,
        "template_name": meta["name"],
        "subject": subject,
        "body": body,
        "context_summary": {
            "profile_id": profile_id,
            "broker_id": broker_id,
            "listing_id": listing_id,
            "full_name": ctx["full_name"],
            "broker_name": ctx["broker_name"],
        },
    }


def suggest_template_for_broker(broker: Broker | None) -> str:
    if not broker:
        return "generic"
    basis = (broker.legal_basis or "generic").lower()
    if basis in TEMPLATES:
        return basis
    if basis == "site_policy":
        return "generic"
    return "generic"
