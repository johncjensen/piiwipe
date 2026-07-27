from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.db import get_session
from app.models.enums import IdentifierKind
from app.models.tables import Profile, ProfileIdentifier
from app.schemas.profiles import (
    IdentifierCreate,
    IdentifierRead,
    ProfileRead,
    ProfileWithIdentifiers,
)
from app.services.audit import log_event
from app.services.crypto_pii import decrypt_value_json, encrypt_value_json
from app.services.settings_store import get_setting, set_setting

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


class OnboardingAddress(BaseModel):
    street: str = ""
    city: str = ""
    state: str = ""
    zip: str = ""
    country: str = "US"
    is_current: bool = True


class OnboardingRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    aliases: list[str] = Field(default_factory=list)
    addresses: list[OnboardingAddress] = Field(default_factory=list)
    dob: str | None = Field(
        default=None,
        description="Optional YYYY-MM-DD for verification letters",
    )
    notes: str | None = None
    is_primary: bool = True
    mark_complete: bool = True


class OnboardingStatus(BaseModel):
    complete: bool
    profiles_count: int
    has_primary: bool
    suggested_next: str


def _as_profile_with_ids(session: Session, profile: Profile) -> ProfileWithIdentifiers:
    identifiers = session.exec(
        select(ProfileIdentifier).where(ProfileIdentifier.profile_id == profile.id)
    ).all()
    return ProfileWithIdentifiers(
        **ProfileRead.model_validate(profile).model_dump(),
        identifiers=[
            IdentifierRead(
                id=i.id,
                profile_id=i.profile_id,
                kind=i.kind,
                value_json=decrypt_value_json(i.value_json),
                is_current=i.is_current,
                notes=i.notes,
                created_at=i.created_at,
            )
            for i in identifiers
        ],
    )


@router.get("/status", response_model=OnboardingStatus)
def onboarding_status(session: Session = Depends(get_session)) -> OnboardingStatus:
    profiles = list(session.exec(select(Profile).where(Profile.archived_at.is_(None))).all())
    complete = bool(get_setting(session, "onboarding_complete", False))
    # Auto-complete if user already has profiles (e.g. seeded / upgraded)
    if profiles and not complete:
        complete = True
    has_primary = any(p.is_primary for p in profiles)
    if not profiles:
        next_step = "Create your primary profile in the onboarding wizard."
    elif not complete:
        next_step = "Finish onboarding, then review brokers and add any known listings."
    else:
        next_step = "Add listings as you find them; automation comes in Phase 2."
    return OnboardingStatus(
        complete=complete and len(profiles) > 0,
        profiles_count=len(profiles),
        has_primary=has_primary,
        suggested_next=next_step,
    )


@router.post(
    "/complete",
    response_model=ProfileWithIdentifiers,
    status_code=status.HTTP_201_CREATED,
)
def complete_onboarding(
    body: OnboardingRequest,
    session: Session = Depends(get_session),
) -> ProfileWithIdentifiers:
    if body.is_primary:
        for existing in session.exec(select(Profile).where(Profile.is_primary == True)).all():  # noqa: E712
            existing.is_primary = False
            session.add(existing)

    profile = Profile(
        display_name=body.display_name.strip(),
        is_primary=body.is_primary,
        notes=body.notes,
    )
    session.add(profile)
    session.flush()

    identifiers: list[IdentifierCreate] = []
    full_name = (body.full_name or body.display_name).strip()
    identifiers.append(
        IdentifierCreate(kind=IdentifierKind.full_name, value_json={"value": full_name})
    )
    if body.email and body.email.strip():
        identifiers.append(
            IdentifierCreate(kind=IdentifierKind.email, value_json={"value": body.email.strip()})
        )
    if body.phone and body.phone.strip():
        phone = body.phone.strip()
        digits = "".join(c for c in phone if c.isdigit())
        e164 = phone if phone.startswith("+") else None
        if not e164 and len(digits) == 10:
            e164 = f"+1{digits}"
        elif not e164 and len(digits) == 11 and digits.startswith("1"):
            e164 = f"+{digits}"
        identifiers.append(
            IdentifierCreate(
                kind=IdentifierKind.phone,
                value_json={"value": phone, "e164": e164 or phone},
            )
        )
    for alias in body.aliases:
        if alias and alias.strip():
            identifiers.append(
                IdentifierCreate(kind=IdentifierKind.alias, value_json={"value": alias.strip()})
            )
    for addr in body.addresses:
        if any([addr.street, addr.city, addr.state, addr.zip]):
            identifiers.append(
                IdentifierCreate(
                    kind=IdentifierKind.address,
                    value_json={
                        "street": addr.street,
                        "city": addr.city,
                        "state": addr.state,
                        "zip": addr.zip,
                        "country": addr.country,
                    },
                    is_current=addr.is_current,
                )
            )
    if body.dob and body.dob.strip():
        identifiers.append(
            IdentifierCreate(kind=IdentifierKind.dob, value_json={"value": body.dob.strip()})
        )

    for ident in identifiers:
        session.add(
            ProfileIdentifier(
                profile_id=profile.id,
                kind=ident.kind,
                value_json=encrypt_value_json(ident.value_json),
                is_current=ident.is_current,
                notes=ident.notes,
            )
        )

    if body.mark_complete:
        set_setting(session, "onboarding_complete", True)
        set_setting(session, "onboarding_completed_at", datetime.now(timezone.utc).isoformat())

    log_event(
        session,
        action="onboarding.completed",
        entity_type="profile",
        entity_id=profile.id,
        detail={"display_name": profile.display_name, "identifier_count": len(identifiers)},
    )
    session.commit()
    session.refresh(profile)
    return _as_profile_with_ids(session, profile)


@router.post("/skip")
def skip_onboarding(session: Session = Depends(get_session)) -> dict[str, bool]:
    """Mark onboarding done without creating a profile (power users)."""
    profiles = list(session.exec(select(Profile).where(Profile.archived_at.is_(None))).all())
    if not profiles:
        raise HTTPException(
            status_code=400,
            detail="Create at least one profile before skipping the rest of onboarding",
        )
    set_setting(session, "onboarding_complete", True)
    log_event(session, action="onboarding.skipped", entity_type="settings", entity_id=None)
    session.commit()
    return {"complete": True}
