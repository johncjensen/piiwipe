"""Single-user session tokens (HMAC-signed)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from base64 import urlsafe_b64decode, urlsafe_b64encode

from app.config import get_settings

COOKIE_NAME = "piiwipe_session"


def _signing_key() -> bytes:
    settings = get_settings()
    material = settings.auth_secret.strip() or settings.auth_password.strip() or "dev-insecure"
    return hashlib.sha256(material.encode("utf-8")).digest()


def create_session_token() -> str:
    settings = get_settings()
    exp = int(time.time()) + max(1, settings.session_ttl_hours) * 3600
    nonce = secrets.token_hex(16)
    body = f"{exp}.{nonce}"
    sig = hmac.new(_signing_key(), body.encode("utf-8"), hashlib.sha256).hexdigest()
    raw = f"{body}.{sig}".encode()
    return urlsafe_b64encode(raw).decode("utf-8").rstrip("=")


def verify_session_token(token: str | None) -> bool:
    if not token:
        return False
    settings = get_settings()
    if not settings.auth_required:
        return True
    try:
        pad = "=" * (-len(token) % 4)
        raw = urlsafe_b64decode(token + pad).decode("utf-8")
        exp_s, nonce, sig = raw.rsplit(".", 2)
        body = f"{exp_s}.{nonce}"
        expected = hmac.new(_signing_key(), body.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return False
        if int(exp_s) < int(time.time()):
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def check_password(password: str) -> bool:
    settings = get_settings()
    if not settings.auth_required:
        return True
    return hmac.compare_digest(password, settings.auth_password)
