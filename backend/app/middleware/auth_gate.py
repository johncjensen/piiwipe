"""HTTP middleware: require session when PIIWIPE_AUTH_PASSWORD is set."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import get_settings
from app.services.auth import COOKIE_NAME, verify_session_token

PUBLIC_EXACT = {
    "/api/health",
    "/api/auth/login",
    "/api/auth/status",
    "/api/auth/logout",
    "/api/docs",
    "/api/openapi.json",
    "/api/redoc",
}


def _is_public(path: str) -> bool:
    if path in PUBLIC_EXACT:
        return True
    if path.startswith("/api/docs") or path.startswith("/api/redoc"):
        return True
    # Non-API routes (static UI / SPA) are public so the login page can load
    if not path.startswith("/api"):
        return True
    return False


class AuthGateMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)

        settings = get_settings()
        if not settings.auth_required:
            return await call_next(request)

        path = request.url.path
        if _is_public(path):
            return await call_next(request)

        token = None
        auth = request.headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            token = auth.split(" ", 1)[1].strip()
        if not token:
            token = request.cookies.get(COOKIE_NAME)

        if verify_session_token(token):
            return await call_next(request)

        return JSONResponse(
            status_code=401,
            content={"detail": "Authentication required"},
        )
