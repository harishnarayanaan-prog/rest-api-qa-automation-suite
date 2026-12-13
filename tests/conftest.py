"""Shared pytest fixtures for isolated SUT instances and ApiClient."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apiqa.builders import SeededDataBuilder
from apiqa.client import ApiClient
from apiqa.config import ApiQaConfig
from sut.app import create_sut_app
from sut.config import SutConfig, parse_defects
from sut.security import create_token, hash_password


@pytest.fixture()
def builder() -> SeededDataBuilder:
    return SeededDataBuilder(seed=42)


@pytest.fixture()
def sut_config(tmp_path: Path) -> SutConfig:
    return SutConfig(
        db_path=str(tmp_path / "test_sut.db"),
        defects=parse_defects(),
        rate_limit_max_attempts=5,
        rate_limit_window_seconds=60.0,
    )


@pytest.fixture()
def sut_app(sut_config: SutConfig):
    return create_sut_app(sut_config)


@pytest.fixture()
def client(sut_app) -> Generator[ApiClient, None, None]:
    with TestClient(sut_app, raise_server_exceptions=False) as tc, ApiClient(
        ApiQaConfig(base_url="http://127.0.0.1:8000"), client=tc
    ) as c:
        yield c


@pytest.fixture()
def admin_token(sut_app, sut_config: SutConfig) -> str:
    """Seed an admin user directly in SUT DB and return a valid admin JWT."""
    db = sut_app.state.db
    with db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, username, password_hash, role, created_at) "
            "VALUES (?, ?, ?, 'admin', '2026-12-13T00:00:00Z')",
            ("admin@example.com", "admin", hash_password("AdminPass123!")),
        )
        admin_id = cur.lastrowid
    return create_token(admin_id, "admin", sut_config)


@pytest.fixture()
def user_a(client: ApiClient, builder: SeededDataBuilder) -> dict:
    payload = builder.user_payload("alice")
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code in (200, 201), resp.text
    return {**resp.json(), "password": payload["password"]}


@pytest.fixture()
def user_b(client: ApiClient, builder: SeededDataBuilder) -> dict:
    payload = builder.user_payload("bob")
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code in (200, 201), resp.text
    return {**resp.json(), "password": payload["password"]}
