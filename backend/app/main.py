from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session

from app import __version__
from app.api import (
    audit,
    auth,
    brokers,
    dashboard,
    geo,
    jobs,
    legal,
    listings,
    onboarding,
    profiles,
    tasks,
)
from app.api import settings as settings_api
from app.config import get_settings
from app.db import get_engine, init_db
from app.engine.browser import start_browser_pool, stop_browser_pool
from app.engine.playbook_loader import PlaybookLoader
from app.middleware.auth_gate import AuthGateMiddleware
from app.schemas.common import HealthResponse
from app.services.brokers_sync import sync_brokers_from_playbooks
from app.services.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    cfg.ensure_dirs()
    init_db()

    try:
        loader = PlaybookLoader(cfg.playbooks_dir)
        with Session(get_engine()) as session:
            sync_brokers_from_playbooks(session, loader)
        app.state.playbooks_count = len(loader.list_ids())
    except Exception as exc:  # noqa: BLE001
        app.state.playbooks_count = 0
        app.state.playbooks_error = str(exc)

    if cfg.automation_enabled and not cfg.dry_run:
        try:
            await start_browser_pool()
        except Exception as exc:  # noqa: BLE001
            app.state.browser_error = str(exc)

    if cfg.automation_enabled and cfg.scheduler_enabled:
        start_scheduler()

    yield

    stop_scheduler()
    await stop_browser_pool()


app = FastAPI(
    title="Piiwipe",
    description="Personal data broker / people-search removal system",
    version=__version__,
    lifespan=lifespan,
)

_cfg = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cfg.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(AuthGateMiddleware)

api = FastAPI(title="Piiwipe API", version=__version__)
api.include_router(auth.router)
api.include_router(profiles.router)
api.include_router(tasks.router)
api.include_router(dashboard.router)
api.include_router(brokers.router)
api.include_router(listings.router)
api.include_router(legal.router)
api.include_router(audit.router)
api.include_router(onboarding.router)
api.include_router(settings_api.router)
api.include_router(jobs.router)
api.include_router(geo.router)


@api.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    cfg = get_settings()
    playbooks_loaded = getattr(app.state, "playbooks_count", 0)
    try:
        loader = PlaybookLoader(cfg.playbooks_dir)
        playbooks_loaded = len(loader.load_all(validate=False))
    except Exception:  # noqa: BLE001
        pass

    return HealthResponse(
        status="ok",
        version=__version__,
        database=str(cfg.data_dir / "piiwipe.db"),
        playbooks_loaded=playbooks_loaded,
        automation_enabled=cfg.automation_enabled,
        dry_run=cfg.dry_run,
        auth_required=cfg.auth_required,
        encryption_enabled=cfg.encryption_enabled,
    )


app.mount("/api", api)

# SvelteKit adapter-static emits index.html + /_app/* (not /assets/*).
_static_dir = Path(__file__).resolve().parent / "static"
if _static_dir.is_dir() and (_static_dir / "index.html").exists():
    _app_assets = _static_dir / "_app"
    if _app_assets.is_dir():
        app.mount("/_app", StaticFiles(directory=_app_assets), name="sveltekit_app")

    def _safe_static_file(relative: str) -> Path | None:
        """Return a file under static/ if it exists (no path traversal)."""
        if not relative or relative.startswith("/"):
            return None
        candidate = (_static_dir / relative).resolve()
        root = _static_dir.resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    @app.get("/")
    async def spa_root():
        return FileResponse(_static_dir / "index.html")

    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        # Serve prerendered HTML or other static files when present
        for rel in (full_path, f"{full_path}.html", f"{full_path}/index.html"):
            found = _safe_static_file(rel)
            if found is not None:
                return FileResponse(found)
        return FileResponse(_static_dir / "index.html")
