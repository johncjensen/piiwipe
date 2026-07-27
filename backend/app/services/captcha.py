"""CAPTCHA solving with CapSolver (optional) and human-queue fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger("piiwipe.captcha")


@dataclass
class CaptchaResult:
    solved: bool
    token: str | None = None
    provider: str | None = None
    error: str | None = None
    needs_human: bool = False


async def solve_recaptcha_v2(
    *,
    website_url: str,
    website_key: str,
    metadata: dict[str, Any] | None = None,
) -> CaptchaResult:
    """Attempt CapSolver; on missing key or failure, signal human required."""
    settings = get_settings()
    if not settings.capsolver_api_key:
        return CaptchaResult(
            solved=False,
            needs_human=True,
            error="No CapSolver API key configured",
            provider=None,
        )

    payload = {
        "clientKey": settings.capsolver_api_key,
        "task": {
            "type": "ReCaptchaV2TaskProxyLess",
            "websiteURL": website_url,
            "websiteKey": website_key,
            **(metadata or {}),
        },
    }
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            create = await client.post("https://api.capsolver.com/createTask", json=payload)
            create.raise_for_status()
            data = create.json()
            if data.get("errorId"):
                return CaptchaResult(
                    solved=False,
                    needs_human=True,
                    error=str(data.get("errorDescription") or data),
                    provider="capsolver",
                )
            task_id = data.get("taskId")
            # Poll briefly
            for _ in range(40):
                res = await client.post(
                    "https://api.capsolver.com/getTaskResult",
                    json={"clientKey": settings.capsolver_api_key, "taskId": task_id},
                )
                res.raise_for_status()
                body = res.json()
                if body.get("status") == "ready":
                    token = (body.get("solution") or {}).get("gRecaptchaResponse")
                    if token:
                        return CaptchaResult(
                            solved=True, token=token, provider="capsolver"
                        )
                    break
                if body.get("status") == "failed" or body.get("errorId"):
                    return CaptchaResult(
                        solved=False,
                        needs_human=True,
                        error=str(body.get("errorDescription") or body),
                        provider="capsolver",
                    )
                import asyncio

                await asyncio.sleep(3)
    except Exception as exc:  # noqa: BLE001
        logger.warning("CapSolver error: %s", exc)
        return CaptchaResult(
            solved=False,
            needs_human=True,
            error=str(exc),
            provider="capsolver",
        )

    return CaptchaResult(
        solved=False,
        needs_human=True,
        error="Captcha solve timed out",
        provider="capsolver",
    )
