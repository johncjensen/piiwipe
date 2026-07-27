from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.db import get_session
from app.models.tables import Profile, ProfileIdentifier
from app.schemas.profiles import (
    IdentifierCreate,
    IdentifierRead,
    ProfileCreate,
    ProfileRead,
    ProfileUpdate,
    ProfileWithIdentifiers,
)
from app.services.audit import log_event
from app.services.crypto_pii import decrypt_value_json, encrypt_value_json

router = APIRouter(prefix="/profiles", tags=["profiles"])


def _identifier_read(ident: ProfileIdentifier) -> IdentifierRead:
    return IdentifierRead(
        id=ident.id,
        profile_id=ident.profile_id,
        kind=ident.kind,
        value_json=decrypt_value_json(ident.value_json),
        is_current=ident.is_current,
        notes=ident.notes,
        created_at=ident.created_at,
    )


def _profile_with_identifiers(session: Session, profile: Profile) -> ProfileWithIdentifiers:
    identifiers = session.exec(
        select(ProfileIdentifier).where(ProfileIdentifier.profile_id == profile.id)
    ).all()
    return ProfileWithIdentifiers(
        **ProfileRead.model_validate(profile).model_dump(),
        identifiers=[_identifier_read(i) for i in identifiers],
    )


@router.get("", response_model=list[ProfileRead])
def list_profiles(
    include_archived: bool = False,
    session: Session = Depends(get_session),
) -> list[Profile]:
    stmt = select(Profile).order_by(Profile.is_primary.desc(), Profile.display_name)
    if not include_archived:
        stmt = stmt.where(Profile.archived_at.is_(None))
    return list(session.exec(stmt).all())


@router.post("", response_model=ProfileWithIdentifiers, status_code=status.HTTP_201_CREATED)
def create_profile(
    body: ProfileCreate,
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

    for ident in body.identifiers:
        session.add(
            ProfileIdentifier(
                profile_id=profile.id,
                kind=ident.kind,
                value_json=encrypt_value_json(ident.value_json),
                is_current=ident.is_current,
                notes=ident.notes,
            )
        )

    log_event(
        session,
        action="profile.created",
        entity_type="profile",
        entity_id=profile.id,
        detail={"display_name": profile.display_name},
    )
    session.commit()
    session.refresh(profile)
    return _profile_with_identifiers(session, profile)


@router.get("/{profile_id}", response_model=ProfileWithIdentifiers)
def get_profile(
    profile_id: str,
    session: Session = Depends(get_session),
) -> ProfileWithIdentifiers:
    profile = session.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _profile_with_identifiers(session, profile)


@router.patch("/{profile_id}", response_model=ProfileWithIdentifiers)
def update_profile(
    profile_id: str,
    body: ProfileUpdate,
    session: Session = Depends(get_session),
) -> ProfileWithIdentifiers:
    profile = session.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    if body.is_primary is True:
        for existing in session.exec(select(Profile).where(Profile.is_primary == True)).all():  # noqa: E712
            if existing.id != profile.id:
                existing.is_primary = False
                session.add(existing)

    if body.display_name is not None:
        profile.display_name = body.display_name.strip()
    if body.is_primary is not None:
        profile.is_primary = body.is_primary
    if body.notes is not None:
        profile.notes = body.notes
    if body.archived is True and profile.archived_at is None:
        profile.archived_at = datetime.now(timezone.utc)
    elif body.archived is False:
        profile.archived_at = None

    profile.updated_at = datetime.now(timezone.utc)
    session.add(profile)
    log_event(
        session,
        action="profile.updated",
        entity_type="profile",
        entity_id=profile.id,
    )
    session.commit()
    session.refresh(profile)
    return _profile_with_identifiers(session, profile)


@router.post(
    "/{profile_id}/identifiers",
    response_model=IdentifierRead,
    status_code=status.HTTP_201_CREATED,
)
def add_identifier(
    profile_id: str,
    body: IdentifierCreate,
    session: Session = Depends(get_session),
) -> ProfileIdentifier:
    profile = session.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    ident = ProfileIdentifier(
        profile_id=profile_id,
        kind=body.kind,
        value_json=encrypt_value_json(body.value_json),
        is_current=body.is_current,
        notes=body.notes,
    )
    session.add(ident)
    profile.updated_at = datetime.now(timezone.utc)
    session.add(profile)
    log_event(
        session,
        action="profile.identifier_added",
        entity_type="profile",
        entity_id=profile_id,
        detail={"kind": body.kind.value},
    )
    session.commit()
    session.refresh(ident)
    return _identifier_read(ident)


@router.patch("/{profile_id}/identifiers/{identifier_id}", response_model=IdentifierRead)
def update_identifier(
    profile_id: str,
    identifier_id: str,
    body: IdentifierCreate,
    session: Session = Depends(get_session),
) -> IdentifierRead:
    ident = session.get(ProfileIdentifier, identifier_id)
    if not ident or ident.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="Identifier not found")
    profile = session.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    ident.kind = body.kind
    ident.value_json = encrypt_value_json(body.value_json)
    ident.is_current = body.is_current
    ident.notes = body.notes
    session.add(ident)
    profile.updated_at = datetime.now(timezone.utc)
    session.add(profile)
    log_event(
        session,
        action="profile.identifier_updated",
        entity_type="profile",
        entity_id=profile_id,
        detail={"identifier_id": identifier_id, "kind": body.kind.value},
    )
    session.commit()
    session.refresh(ident)
    return _identifier_read(ident)


@router.delete("/{profile_id}/identifiers/{identifier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_identifier(
    profile_id: str,
    identifier_id: str,
    session: Session = Depends(get_session),
) -> None:
    ident = session.get(ProfileIdentifier, identifier_id)
    if not ident or ident.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="Identifier not found")
    session.delete(ident)
    log_event(
        session,
        action="profile.identifier_deleted",
        entity_type="profile",
        entity_id=profile_id,
        detail={"identifier_id": identifier_id},
    )
    session.commit()
