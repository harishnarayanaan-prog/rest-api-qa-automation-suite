"""Framework configuration with non-local target safety guard."""

import os
from dataclasses import dataclass
from urllib.parse import urlparse

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "testserver"})


def validate_base_url(base_url: str, allow_remote: bool | None = None) -> str:
    """Refuse non-local base URLs unless ALLOW_REMOTE=1 is explicitly set."""
    allow = allow_remote if allow_remote is not None else os.environ.get("ALLOW_REMOTE", "0") == "1"
    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError(f"Invalid APIQA base_url: {base_url!r}")
    if not allow and host not in _LOCAL_HOSTS:
        raise ValueError(
            f"Refusing non-local target {base_url!r} without ALLOW_REMOTE=1"
        )
    return base_url.rstrip("/")


@dataclass(frozen=True)
class ApiQaConfig:
    """Configuration for ApiClient."""

    base_url: str = "http://127.0.0.1:8000"
    timeout_seconds: float = 5.0
    allow_remote: bool = False

    def __post_init__(self) -> None:
        validate_base_url(self.base_url, allow_remote=self.allow_remote)
