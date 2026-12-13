"""Optional live HTTP smoke tests against a running uvicorn server (APIQA_LIVE_URL)."""

import os

import pytest

from apiqa.builders import SeededDataBuilder
from apiqa.client import ApiClient
from apiqa.config import ApiQaConfig

_LIVE_URL = os.environ.get("APIQA_LIVE_URL", "")


@pytest.mark.live
@pytest.mark.skipif(not _LIVE_URL, reason="APIQA_LIVE_URL not set; skipping live HTTP smoke")
def test_live_uvicorn_smoke() -> None:
    builder = SeededDataBuilder(seed=99)
    with ApiClient(ApiQaConfig(base_url=_LIVE_URL)) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["demo_sut"] is True

        u = builder.user_payload("live")
        reg = client.post("/auth/register", json=u)
        assert reg.status_code == 201
        tok = reg.json()["access_token"]

        me = client.get("/auth/me", token=tok)
        assert me.status_code == 200
        assert me.json()["email"] == u["email"]
