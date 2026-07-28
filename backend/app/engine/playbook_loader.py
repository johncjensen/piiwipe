from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator


@dataclass
class Playbook:
    id: str
    name: str
    version: str
    category: str
    priority: int
    enabled: bool
    legal_basis: str
    expected_processing_days: int
    has_captcha: bool
    website_url: str | None
    opt_out_url: str | None
    countries: list[str] = field(default_factory=list)
    search: dict[str, Any] = field(default_factory=dict)
    opt_out: dict[str, Any] = field(default_factory=dict)
    rate_limit: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Playbook:
        raw_countries = data.get("countries") or []
        if isinstance(raw_countries, str):
            raw_countries = [c.strip() for c in raw_countries.split(",") if c.strip()]
        countries = [str(c).strip().upper() for c in raw_countries if str(c).strip()]
        return cls(
            id=data["id"],
            name=data["name"],
            version=str(data.get("version", "0.0.0")),
            category=data.get("category", "people_search"),
            priority=int(data.get("priority", 50)),
            enabled=bool(data.get("enabled", False)),
            legal_basis=data.get("legal_basis", "generic"),
            expected_processing_days=int(data.get("expected_processing_days", 30)),
            has_captcha=bool(data.get("has_captcha", False)),
            website_url=data.get("website_url"),
            opt_out_url=data.get("opt_out_url"),
            countries=countries,
            search=data.get("search") or {},
            opt_out=data.get("opt_out") or {},
            rate_limit=data.get("rate_limit") or {},
            notes=data.get("notes") or "",
            raw=data,
        )


class PlaybookLoader:
    def __init__(self, playbooks_dir: Path):
        self.playbooks_dir = Path(playbooks_dir)
        self.schema_path = self.playbooks_dir / "schemas" / "playbook.schema.json"
        self._validator: Draft202012Validator | None = None
        self._cache: dict[str, Playbook] = {}

    def _load_validator(self) -> Draft202012Validator:
        if self._validator is None:
            if not self.schema_path.exists():
                raise FileNotFoundError(f"Playbook schema not found: {self.schema_path}")
            schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
            self._validator = Draft202012Validator(schema)
        return self._validator

    def load_all(self, *, validate: bool = True) -> list[Playbook]:
        brokers_dir = self.playbooks_dir / "brokers"
        if not brokers_dir.exists():
            return []

        playbooks: list[Playbook] = []
        for path in sorted(brokers_dir.glob("*.yaml")):
            if path.name.startswith("_"):
                continue  # skip templates like _example.yaml unless explicitly wanted
            playbooks.append(self.load_file(path, validate=validate))

        # Also allow _example only when no others? Keep example excluded from runtime.
        self._cache = {p.id: p for p in playbooks}
        return playbooks

    def load_file(self, path: Path, *, validate: bool = True) -> Playbook:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Playbook must be a mapping: {path}")
        if validate:
            errors = sorted(self._load_validator().iter_errors(data), key=lambda e: list(e.path))
            if errors:
                msgs = "; ".join(f"{'/'.join(str(p) for p in e.path)}: {e.message}" for e in errors)
                raise ValueError(f"Invalid playbook {path.name}: {msgs}")
        return Playbook.from_dict(data)

    def get(self, broker_id: str) -> Playbook | None:
        if not self._cache:
            self.load_all()
        return self._cache.get(broker_id)

    def list_ids(self) -> list[str]:
        if not self._cache:
            self.load_all()
        return list(self._cache.keys())
