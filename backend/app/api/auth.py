from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.config import get_settings
from app.services.auth import (
    COOKIE_NAME,
    check_password,
    create_session_token,
    verify_session_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    password: str = Field(min_length=1)


class AuthStatus(BaseModel):
    auth_required: bool
    authenticated: bool
    encryption_enabled: bool
    version_hint: str = "session"


class LoginResponse(BaseModel):
    token: str
    message: str = "ok"


@router.get("/status", response_model=AuthStatus)
def auth_status(request: Request) -> AuthStatus:
    settings = get_settings()
    token = _extract_token(request)
    authed = (not settings.auth_required) or verify_session_token(token)
    return AuthStatus(
        auth_required=settings.auth_required,
        authenticated=authed,
        encryption_enabled=settings.encryption_enabled,
    )


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, response: Response) -> LoginResponse:
    settings = get_settings()
    if not settings.auth_required:
        token = create_session_token()
        _set_cookie(response, token)
        return LoginResponse(token=token, message="auth not required")
    if not check_password(body.password):
        raise HTTPException(status_code=401, detail="Invalid password")
    token = create_session_token()
    _set_cookie(response, token)
    return LoginResponse(token=token)


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"message": "logged out"}


def _extract_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return request.cookies.get(COOKIE_NAME)


def _set_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=max(1, settings.session_ttl_hours) * 3600,
        path="/",
    )
