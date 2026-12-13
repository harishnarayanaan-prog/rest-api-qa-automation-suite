"""Configuration for the demo SUT Orders API."""

import os
from dataclasses import dataclass, field


def parse_defects(raw: str | None = None) -> set[str]:
    """Parse comma-separated defect IDs from SUT_DEFECTS."""
    val = raw if raw is not None else os.environ.get("SUT_DEFECTS", "")
    return {item.strip().upper() for item in val.split(",") if item.strip()}


@dataclass
class SutConfig:
    """Runtime settings for the demo SUT (binds to 127.0.0.1 by default)."""

    host: str = "127.0.0.1"
    port: int = 8000
    db_path: str = "./sut_demo.db"
    jwt_secret: str = "demo-sut-local-only-signing-secret"
    jwt_algorithm: str = "HS256"
    token_ttl_seconds: int = 3600
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])
    defects: set[str] = field(default_factory=parse_defects)
    rate_limit_max_attempts: int = 5
    rate_limit_window_seconds: float = 60.0
