"""Typed httpx client wrapper with redacted request/response logging."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from apiqa.config import ApiQaConfig

logger = logging.getLogger("apiqa.client")
_SENSITIVE_KEYS = frozenset({"password", "password_hash", "access_token", "token", "authorization"})


def redact_mapping(obj: Any) -> Any:
    """Recursively mask sensitive keys before logging or failure formatting."""
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if k.lower() in _SENSITIVE_KEYS else redact_mapping(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_mapping(item) for item in obj]
    return obj


class ApiClient:
    """Typed httpx wrapper supporting ASGI transport or live HTTP base_url."""

    def __init__(
        self,
        config: ApiQaConfig | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.config = config or ApiQaConfig()
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=self.config.base_url,
            timeout=self.config.timeout_seconds,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> ApiClient:
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        req_headers = dict(headers or {})
        if token is not None:
            req_headers["Authorization"] = f"Bearer {token}"

        safe_headers = redact_mapping(req_headers)
        safe_json = redact_mapping(kwargs.get("json"))
        logger.info("request method=%s path=%s headers=%s json=%s", method, path, safe_headers, safe_json)

        resp = self._client.request(method, path, headers=req_headers, **kwargs)
        try:
            body_preview = redact_mapping(resp.json())
        except Exception:
            body_preview = resp.text[:200]
        logger.info("response status=%s path=%s body=%s", resp.status_code, path, body_preview)
        return resp

    def get(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("DELETE", path, **kwargs)


def format_failure(resp: httpx.Response, expected: str) -> str:
    """Format a clear assertion failure message with redacted request/response."""
    req = resp.request
    req_headers = redact_mapping(dict(req.headers))
    try:
        resp_body = redact_mapping(resp.json())
    except Exception:
        resp_body = resp.text[:300]
    return (
        f"Expected {expected}, got {resp.status_code} for {req.method} {req.url.path}\n"
        f"Request headers: {json.dumps(req_headers)}\n"
        f"Response body: {json.dumps(resp_body)}"
    )
