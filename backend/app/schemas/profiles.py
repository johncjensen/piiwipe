from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import IdentifierKind


class IdentifierCreate(BaseModel):
    kind: IdentifierKind
    value_json: dict[str, Any] = Field(default_factory=dict)
    is_current: bool = True
    notes: str | None = None


class IdentifierRead(IdentifierCreate):
    id: str
    profile_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ProfileCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    is_primary: bool = False
    notes: str | None = None
    identifiers: list[IdentifierCreate] = Field(default_factory=list)


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    is_primary: bool | None = None
    notes: str | None = None
    archived: bool | None = None


class ProfileRead(BaseModel):
    id: str
    display_name: str
    is_primary: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None

    model_config = {"from_attributes": True}


class ProfileWithIdentifiers(ProfileRead):
    identifiers: list[IdentifierRead] = Field(default_factory=list)
