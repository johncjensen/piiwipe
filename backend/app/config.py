from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PIIWIPE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = Field(default=Path("./data"))
    playbooks_dir: Path = Field(default=Path("./playbooks"))
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Automation
    automation_enabled: bool = True
    scheduler_enabled: bool = True
    browser_concurrency: int = 2
    browser_headless: bool = True
    dry_run: bool = False
    job_poll_seconds: int = 15
    full_scan_cron_hour: int = 3
    full_scan_cron_minute: int = 15
    default_step_timeout_ms: int = 15000
    navigation_timeout_ms: int = 30000

    # Retention (days); 0 = keep forever
    evidence_retention_days: int = 90
    audit_retention_days: int = 365

    # Auth — empty password = open (LAN-only recommended)
    auth_password: str = ""
    # Optional separate signing secret; falls back to derived from auth_password
    auth_secret: str = ""
    session_ttl_hours: int = 168  # 7 days

    # PII encryption at rest — empty = plaintext JSON in SQLite.
    # Generate with: cryptography.fernet.Fernet.generate_key()
    encryption_key: str = ""

    # Free address autocomplete (OpenStreetMap Nominatim — no API key)
    geocode_enabled: bool = True
    nominatim_url: str = "https://nominatim.openstreetmap.org"
    # Comma-separated ISO country codes; empty = worldwide. US + Canada by default.
    geocode_country_codes: str = "us,ca"
    geocode_user_agent: str = "Piiwipe/1.0 (personal self-hosted privacy tool)"

    capsolver_api_key: str = ""
    twocaptcha_api_key: str = ""

    notify_ntfy_url: str = ""
    notify_discord_webhook: str = ""
    notify_gotify_url: str = ""
    notify_gotify_token: str = ""

    @property
    def database_url(self) -> str:
        db_path = self.data_dir / "piiwipe.db"
        return f"sqlite:///{db_path}"

    @property
    def evidence_dir(self) -> Path:
        return self.data_dir / "evidence"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def auth_required(self) -> bool:
        return bool(self.auth_password.strip())

    @property
    def encryption_enabled(self) -> bool:
        return bool(self.encryption_key.strip())

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.evidence_dir, self.logs_dir):
            try:
                path.mkdir(parents=True, exist_ok=True)
            except PermissionError as exc:
                raise PermissionError(
                    f"Cannot create {path}. On Unraid, map appdata to /data with "
                    "read/write access (container entrypoint also fixes permissions "
                    "when running as root)."
                ) from exc


@lru_cache
def get_settings() -> Settings:
    return Settings()
