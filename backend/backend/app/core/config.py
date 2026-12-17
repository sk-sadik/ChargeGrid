import json
from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings


DEFAULT_SECRET_KEY = "your-secret-key-change-in-production-min-32-chars"


class Settings(BaseSettings):
    app_name: str = "Charge Grid"
    app_env: str = "development"
    debug: bool = False

    # MongoDB
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "chargegrid"

    secret_key: str = DEFAULT_SECRET_KEY
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    allocator_interval_seconds: int = 60
    site_power_cap_kw: int = 50

    ws_heartbeat_interval: int = 30

    # Demo telemetry simulator. Keep enabled for the public demo; set to false
    # if real charger telemetry is the only source of session updates.
    enable_simulator: bool = True

    # Demo seeding. When unset, seeding runs only in the development
    # environment. Set to true/false to override explicitly.
    seed_demo_data: Optional[bool] = None

    # CORS - accepts either a JSON array (["https://a", "https://b"]) or a
    # comma-separated list (https://a,https://b). Stored as a raw string so
    # both formats work reliably across hosting platforms.
    cors_allowed_origins: str = "http://localhost:3000"
    # Optional regex for allowed origins (e.g. https://.*\.onrender\.com).
    cors_allow_origin_regex: str = ""
    # Convenience: single frontend origin (e.g. Vercel/Render prod URL),
    # merged into the allowed origins list.
    frontend_url: str = ""

    @property
    def should_seed_demo_data(self) -> bool:
        """Seeding is opt-in in production, on by default in development."""
        if self.seed_demo_data is not None:
            return self.seed_demo_data
        return self.app_env == "development"

    @property
    def cors_origins(self) -> List[str]:
        origins = self._parse_origins(self.cors_allowed_origins)
        if self.frontend_url:
            frontend = self.frontend_url.strip().rstrip("/")
            if frontend and frontend not in origins:
                origins.append(frontend)
        return origins

    @staticmethod
    def _parse_origins(raw: str) -> List[str]:
        value = (raw or "").strip()
        if not value:
            return []

        if value.startswith("["):
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, list):
                return [
                    str(item).strip().rstrip("/")
                    for item in parsed
                    if str(item).strip()
                ]

        return [item.strip().rstrip("/") for item in value.split(",") if item.strip()]

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
