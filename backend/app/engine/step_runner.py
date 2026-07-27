"""Execute versioned playbook steps against a Playwright page (or dry-run)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from app.config import get_settings
from app.engine.profile_context import resolve_value
from app.services import evidence as evidence_svc
from app.services.captcha import solve_recaptcha_v2

logger = logging.getLogger("piiwipe.steps")


def _format_url(template: str, ctx: dict[str, Any]) -> str:
    """Interpolate playbook URL templates; slugify names for path safety."""

    class Defaults(dict):
        def __missing__(self, key: str) -> str:  # noqa: ARG002
            return ""

    mapping: dict[str, Any] = {}
    for k, v in ctx.items():
        if isinstance(v, str):
            if k in ("first_name", "last_name", "full_name", "city", "state"):
                mapping[k] = quote(v.strip().replace(" ", "-"), safe="-")
            else:
                mapping[k] = quote(v, safe=":/?&=%+@")
        elif isinstance(v, (int, float)):
            mapping[k] = v
    return template.format_map(Defaults(mapping))


@dataclass
class StepOutcome:
    name: str
    action: str
    ok: bool
    message: str = ""
    needs_human: bool = False
    evidence_paths: list[str] = field(default_factory=list)
    extracted: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunResult:
    ok: bool
    needs_human: bool = False
    steps: list[StepOutcome] = field(default_factory=list)
    evidence_paths: list[str] = field(default_factory=list)
    extracted: dict[str, Any] = field(default_factory=dict)
    failed_step: str | None = None
    error: str | None = None

    @property
    def human_messages(self) -> list[str]:
        return [s.message for s in self.steps if s.needs_human]


async def _first_locator(page, selectors: list[str], timeout_ms: int):
    last_err = None
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            await loc.wait_for(state="visible", timeout=timeout_ms)
            return loc, sel
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise TimeoutError(f"No selector matched: {selectors}; last={last_err}")


def _selectors(step: dict[str, Any]) -> list[str]:
    sels: list[str] = []
    if step.get("selector"):
        sels.append(str(step["selector"]))
    for s in step.get("selectors") or []:
        sels.append(str(s))
    return sels


async def run_steps(
    steps: list[dict[str, Any]],
    *,
    page: Any | None,
    ctx: dict[str, Any],
    job_id: str | None = None,
    dry_run: bool | None = None,
) -> RunResult:
    settings = get_settings()
    is_dry = settings.dry_run if dry_run is None else dry_run
    if page is None:
        is_dry = True

    result = RunResult(ok=True)
    evid_dir = evidence_svc.new_evidence_dir("steps", job_id)

    for raw in steps:
        step = dict(raw)
        name = str(step.get("name") or step.get("action") or "step")
        action = str(step.get("action") or "").lower()
        optional = bool(step.get("optional", False))
        timeout_ms = int(step.get("timeout_ms") or settings.default_step_timeout_ms)
        shot_on_fail = bool(step.get("screenshot_on_fail", True))

        outcome = StepOutcome(name=name, action=action, ok=True)

        try:
            if action == "human":
                outcome.ok = False
                outcome.needs_human = True
                outcome.message = step.get("message") or "Playbook requires human action"
                result.needs_human = True
                result.steps.append(outcome)
                result.ok = False
                result.failed_step = name
                break

            if is_dry:
                outcome.message = f"dry-run: {action}"
                if action == "extract":
                    outcome.extracted = {
                        "dry_run_matches": [
                            {
                                "title": f"Dry-run listing for {ctx.get('full_name')}",
                                "url": step.get("url") or "https://example.com/dry-run",
                            }
                        ]
                    }
                    result.extracted.update(outcome.extracted)
                if action == "solve_captcha":
                    outcome.needs_human = True
                    outcome.ok = False
                    outcome.message = "dry-run captcha → human"
                    result.needs_human = True
                    result.steps.append(outcome)
                    result.ok = False
                    result.failed_step = name
                    break
                result.steps.append(outcome)
                continue

            # --- live Playwright actions ---
            if action == "goto":
                url = _format_url(str(step.get("url") or ""), ctx)
                await page.goto(url, wait_until="domcontentloaded")
                outcome.message = f"opened {url}"

            elif action == "wait":
                ms = int(step.get("timeout_ms") or step.get("ms") or 1000)
                await page.wait_for_timeout(ms)
                outcome.message = f"waited {ms}ms"

            elif action == "wait_for":
                sels = _selectors(step)
                await _first_locator(page, sels, timeout_ms)
                outcome.message = f"waited for {sels[0]}"

            elif action == "fill":
                sels = _selectors(step)
                value = resolve_value(step, ctx)
                loc, used = await _first_locator(page, sels, timeout_ms)
                await loc.fill(value)
                outcome.message = f"filled {used}"

            elif action == "click":
                sels = _selectors(step)
                loc, used = await _first_locator(page, sels, timeout_ms)
                await loc.click()
                outcome.message = f"clicked {used}"

            elif action == "select":
                sels = _selectors(step)
                value = resolve_value(step, ctx)
                loc, used = await _first_locator(page, sels, timeout_ms)
                await loc.select_option(value)
                outcome.message = f"selected {value} on {used}"

            elif action == "submit":
                sels = _selectors(step)
                if sels:
                    loc, used = await _first_locator(page, sels, timeout_ms)
                    await loc.click()
                    outcome.message = f"submitted via {used}"
                else:
                    await page.keyboard.press("Enter")
                    outcome.message = "submitted via Enter"

            elif action == "screenshot":
                fname = evidence_svc.unique_name(name, "png")
                data = await page.screenshot(full_page=True)
                path = evidence_svc.write_bytes(evid_dir, fname, data)
                outcome.evidence_paths.append(path)
                result.evidence_paths.append(path)
                outcome.message = path

            elif action == "extract":
                # Collect candidate links/text matching profile name
                pattern = step.get("match_regex") or re.escape(str(ctx.get("full_name") or ""))
                flags = re.I
                compiled = re.compile(pattern, flags)
                matches: list[dict[str, str]] = []
                links = await page.locator("a[href]").all()
                for link in links[:200]:
                    try:
                        text = (await link.inner_text()).strip()
                        href = await link.get_attribute("href")
                        if href and compiled.search(text or ""):
                            matches.append({"title": text[:200], "url": href})
                    except Exception:  # noqa: BLE001
                        continue
                # Also page text snippet
                body_text = await page.inner_text("body")
                page_hit = bool(compiled.search(body_text or ""))
                outcome.extracted = {
                    "matches": matches,
                    "page_text_hit": page_hit,
                    "url": page.url,
                }
                result.extracted.update(outcome.extracted)
                outcome.message = f"{len(matches)} link matches; page_hit={page_hit}"

            elif action == "solve_captcha":
                site_key = step.get("site_key") or step.get("website_key")
                if not site_key:
                    # try data-sitekey on page
                    site_key = await page.evaluate(
                        """() => {
                        const el = document.querySelector('[data-sitekey]');
                        return el ? el.getAttribute('data-sitekey') : null;
                    }"""
                    )
                if not site_key:
                    outcome.ok = False
                    outcome.needs_human = True
                    outcome.message = "CAPTCHA present but site_key unknown"
                    result.needs_human = True
                    result.steps.append(outcome)
                    result.ok = False
                    result.failed_step = name
                    break
                cap = await solve_recaptcha_v2(
                    website_url=page.url, website_key=str(site_key)
                )
                if not cap.solved:
                    outcome.ok = False
                    outcome.needs_human = True
                    outcome.message = cap.error or "CAPTCHA solve failed"
                    result.needs_human = True
                    result.steps.append(outcome)
                    result.ok = False
                    result.failed_step = name
                    break
                # Inject token into common textarea
                await page.evaluate(
                    """(token) => {
                    const el = document.querySelector('[name="g-recaptcha-response"]');
                    if (el) { el.style.display = 'block'; el.value = token; }
                }""",
                    cap.token,
                )
                outcome.message = f"captcha solved via {cap.provider}"

            else:
                if optional:
                    outcome.message = f"unknown optional action skipped: {action}"
                else:
                    raise ValueError(f"Unknown action: {action}")

        except Exception as exc:  # noqa: BLE001
            outcome.ok = False
            outcome.message = str(exc)
            if shot_on_fail and page is not None and not is_dry:
                try:
                    fname = evidence_svc.unique_name(f"fail_{name}", "png")
                    data = await page.screenshot(full_page=True)
                    path = evidence_svc.write_bytes(evid_dir, fname, data)
                    outcome.evidence_paths.append(path)
                    result.evidence_paths.append(path)
                except Exception:  # noqa: BLE001
                    pass
            result.steps.append(outcome)
            if optional:
                continue
            result.ok = False
            result.failed_step = name
            result.error = str(exc)
            break

        result.steps.append(outcome)

    if result.steps and not result.ok and result.needs_human is False:
        # non-human failure
        pass
    return result
