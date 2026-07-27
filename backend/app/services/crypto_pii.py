"""Optional Fernet encryption for identifier value_json blobs."""

from __future__ import annotations

import base64
import json
import logging
from typing import Any

from app.config import get_settings

logger = logging.getLogger("piiwipe.crypto")

ENC_MARKER = "_enc"

_fernet = None
_fernet_failed = False


def _get_fernet():
    global _fernet, _fernet_failed
    if _fernet_failed:
        return None
    if _fernet is not None:
        return _fernet
    key = get_settings().encryption_key.strip()
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet

        # Accept raw url-safe base64 key or pass-through if already valid
        raw = key.encode("utf-8")
        _fernet = Fernet(raw)
        return _fernet
    except Exception as exc:  # noqa: BLE001
        logger.error("Invalid PIIWIPE_ENCRYPTION_KEY: %s", exc)
        _fernet_failed = True
        return None


def reset_crypto_cache() -> None:
    global _fernet, _fernet_failed
    _fernet = None
    _fernet_failed = False


def encrypt_value_json(data: dict[str, Any]) -> dict[str, Any]:
    """Store as {"_enc": "<token>"} when encryption is enabled."""
    f = _get_fernet()
    if f is None:
        return data
    if ENC_MARKER in data and len(data) == 1:
        return data  # already encrypted
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8")
    token = f.encrypt(payload).decode("utf-8")
    return {ENC_MARKER: token}


def decrypt_value_json(data: dict[str, Any] | None) -> dict[str, Any]:
    if not data:
        return {}
    if ENC_MARKER not in data:
        return data
    f = _get_fernet()
    if f is None:
        # Key missing but ciphertext present — do not leak ciphertext as fields
        logger.warning("Encrypted identifier present but encryption key not configured")
        return {"_error": "encrypted_unavailable"}
    try:
        raw = f.decrypt(data[ENC_MARKER].encode("utf-8"))
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to decrypt identifier: %s", exc)
        return {"_error": "decrypt_failed"}


def generate_key() -> str:
    from cryptography.fernet import Fernet

    return Fernet.generate_key().decode("utf-8")


def derive_display_key_fingerprint() -> str | None:
    """Non-secret fingerprint so UI can show encryption is active."""
    key = get_settings().encryption_key.strip()
    if not key:
        return None
    digest = base64.urlsafe_b64encode(key.encode("utf-8")[:8]).decode("utf-8")
    return digest[:12]
