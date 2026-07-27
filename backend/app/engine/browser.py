"""Playwright browser pool with concurrency limit."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from app.config import get_settings

logger = logging.getLogger("piiwipe.browser")

_playwright = None
_browser = None
_sem: asyncio.Semaphore | None = None
_lock = asyncio.Lock()


def playwright_available() -> bool:
    try:
        import playwright  # noqa: F401

        return True
    except ImportError:
        return False


async def start_browser_pool() -> None:
    global _playwright, _browser, _sem
    settings = get_settings()
    if settings.dry_run:
        logger.info("Browser pool skipped (dry_run=true)")
        return
    if not playwright_available():
        logger.warning("Playwright not installed — automation will use dry-run fallback")
        return

    async with _lock:
        if _browser is not None:
            return
        from playwright.async_api import async_playwright

        _sem = asyncio.Semaphore(max(1, settings.browser_concurrency))
        _playwright = await async_playwright().start()
        # --no-sandbox: required when container runs as root (Unraid volume mounts)
        _browser = await _playwright.chromium.launch(
            headless=settings.browser_headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-setuid-sandbox",
            ],
        )
        logger.info(
            "Browser pool started (concurrency=%s headless=%s)",
            settings.browser_concurrency,
            settings.browser_headless,
        )


async def stop_browser_pool() -> None:
    global _playwright, _browser, _sem
    async with _lock:
        if _browser is not None:
            await _browser.close()
            _browser = None
        if _playwright is not None:
            await _playwright.stop()
            _playwright = None
        _sem = None
        logger.info("Browser pool stopped")


@asynccontextmanager
async def browser_page():
    """Yield a (context, page) pair. Falls back to None, None in dry-run."""
    settings = get_settings()
    if settings.dry_run or _browser is None:
        if not settings.dry_run and _browser is None:
            # Lazy start once
            try:
                await start_browser_pool()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not start browser: %s", exc)
        if settings.dry_run or _browser is None:
            yield None, None
            return

    assert _sem is not None
    await _sem.acquire()
    context = None
    try:
        context = await _browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="en-US",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()
        page.set_default_timeout(settings.default_step_timeout_ms)
        page.set_default_navigation_timeout(settings.navigation_timeout_ms)
        # Light stealth: hide webdriver flag
        await page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        yield context, page
    finally:
        if context is not None:
            await context.close()
        _sem.release()


async def try_stealth(page: Any) -> None:
    """Optional playwright-stealth if installed."""
    try:
        from playwright_stealth import stealth_async

        await stealth_async(page)
    except Exception:  # noqa: BLE001
        pass
