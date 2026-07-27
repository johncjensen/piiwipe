"""Sparse notification adapters — only high-signal events."""

from __future__ import annotations

import logging
from enum import StrEnum

import httpx

from app.config import get_settings

logger = logging.getLogger("piiwipe.notify")


class NotifyKind(StrEnum):
    finding = "finding"
    human_required = "human_required"
    monthly_summary = "monthly_summary"
    system_error = "system_error"
    job_failed = "job_failed"


async def notify(kind: NotifyKind, title: str, body: str) -> list[str]:
    """Send to all configured channels. Returns list of channel names that succeeded."""
    settings = get_settings()
    message = f"**{title}**\n{body}" if kind != NotifyKind.monthly_summary else f"{title}\n{body}"
    sent: list[str] = []

    if settings.notify_ntfy_url:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(
                    settings.notify_ntfy_url,
                    content=body.encode("utf-8"),
                    headers={
                        "Title": title[:120],
                        "Tags": "lock,warning" if kind != NotifyKind.finding else "eyes",
                        "Priority": "high"
                        if kind in (NotifyKind.human_required, NotifyKind.system_error)
                        else "default",
                    },
                )
                r.raise_for_status()
                sent.append("ntfy")
        except Exception as exc:  # noqa: BLE001
            logger.warning("ntfy failed: %s", exc)

    if settings.notify_discord_webhook:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(
                    settings.notify_discord_webhook,
                    json={"content": message[:1900]},
                )
                r.raise_for_status()
                sent.append("discord")
        except Exception as exc:  # noqa: BLE001
            logger.warning("discord failed: %s", exc)

    if settings.notify_gotify_url and settings.notify_gotify_token:
        try:
            url = settings.notify_gotify_url.rstrip("/") + "/message"
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(
                    url,
                    params={"token": settings.notify_gotify_token},
                    json={
                        "title": title[:120],
                        "message": body[:4000],
                        "priority": 8
                        if kind in (NotifyKind.human_required, NotifyKind.system_error)
                        else 5,
                    },
                )
                r.raise_for_status()
                sent.append("gotify")
        except Exception as exc:  # noqa: BLE001
            logger.warning("gotify failed: %s", exc)

    if not sent:
        logger.info("notify[%s] (no channels): %s — %s", kind, title, body[:200])
    return sent
