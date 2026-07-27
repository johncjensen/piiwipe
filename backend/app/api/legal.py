from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.db import get_session
from app.models.tables import Broker, Listing
from app.services.audit import log_event
from app.services.legal import list_templates, render_letter, suggest_template_for_broker

router = APIRouter(prefix="/legal", tags=["legal"])


class TemplateInfo(BaseModel):
    id: str
    name: str
    description: str
    legal_basis: str


class GenerateRequest(BaseModel):
    template_id: str = Field(description="ccpa | gdpr | generic")
    profile_id: str
    broker_id: str | None = None
    listing_id: str | None = None
    extra_notes: str | None = None


class GenerateResponse(BaseModel):
    template_id: str
    template_name: str
    subject: str
    body: str
    context_summary: dict


class SuggestResponse(BaseModel):
    template_id: str
    reason: str


@router.get("/templates", response_model=list[TemplateInfo])
def get_templates() -> list[TemplateInfo]:
    return [TemplateInfo(**t) for t in list_templates()]


@router.get("/suggest", response_model=SuggestResponse)
def suggest_template(
    broker_id: str | None = None,
    listing_id: str | None = None,
    session: Session = Depends(get_session),
) -> SuggestResponse:
    broker = None
    if listing_id:
        listing = session.get(Listing, listing_id)
        if listing:
            broker = session.get(Broker, listing.broker_id)
    elif broker_id:
        broker = session.get(Broker, broker_id)

    tid = suggest_template_for_broker(broker)
    if broker:
        reason = f"Broker legal_basis={broker.legal_basis}"
    else:
        reason = "No broker context; default generic"
    return SuggestResponse(template_id=tid, reason=reason)


@router.post("/generate", response_model=GenerateResponse)
def generate_letter(
    body: GenerateRequest,
    session: Session = Depends(get_session),
) -> GenerateResponse:
    try:
        result = render_letter(
            session,
            template_id=body.template_id,
            profile_id=body.profile_id,
            broker_id=body.broker_id,
            listing_id=body.listing_id,
            extra_notes=body.extra_notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    log_event(
        session,
        action="legal.letter_generated",
        entity_type="profile",
        entity_id=body.profile_id,
        detail={
            "template_id": body.template_id,
            "broker_id": body.broker_id,
            "listing_id": body.listing_id,
        },
    )
    session.commit()
    return GenerateResponse(**result)
