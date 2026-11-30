"""Environment-based configuration. No secrets have defaults that work in production."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO_DATA = _HERE.parent.parent / "data"
_BUNDLED_DATA = _HERE / "data"  # the Lambda package copies data/ here


def _data_root() -> Path:
    return _BUNDLED_DATA if (_BUNDLED_DATA / "citypack").is_dir() else _REPO_DATA


@dataclass
class Settings:
    data_root: Path = field(default_factory=lambda: Path(os.environ.get("NIVARA_DATA_DIR") or _data_root()))
    default_region: str = field(default_factory=lambda: os.environ.get("DEFAULT_REGION", "mumbai-pilot"))
    store: str = field(default_factory=lambda: os.environ.get("STORE", "memory"))  # memory | file | dynamodb
    table_name: str = field(default_factory=lambda: os.environ.get("TABLE_NAME", "nivara"))
    file_store_path: Path = field(default_factory=lambda: Path(os.environ.get("FILE_STORE_PATH", ".localdata/store.json")))
    token_secret: str = field(default_factory=lambda: os.environ.get("TOKEN_SECRET", ""))
    responders_json: str = field(default_factory=lambda: os.environ.get("RESPONDERS_JSON", "{}"))
    allowed_origins: list[str] = field(default_factory=lambda: [
        o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()
    ])
    weather_enabled: bool = field(default_factory=lambda: os.environ.get("WEATHER_ENABLED", "true").lower() == "true")
    add_cors_headers: bool = field(default_factory=lambda: os.environ.get("ADD_CORS_HEADERS", "true").lower() == "true")
    reports_per_window: int = field(default_factory=lambda: int(os.environ.get("REPORTS_PER_WINDOW", "6")))
    rate_window_s: int = 600

    @property
    def responders(self) -> dict[str, str]:
        try:
            data = json.loads(self.responders_json or "{}")
            return {str(k): str(v) for k, v in data.items()}
        except json.JSONDecodeError:
            return {}


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings(**overrides) -> Settings:
    """Used by tests and the local server to rebuild settings."""
    global _settings
    _settings = Settings()
    for k, v in overrides.items():
        setattr(_settings, k, v)
    return _settings
