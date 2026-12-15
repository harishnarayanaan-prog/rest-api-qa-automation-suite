"""Systematic OpenAPI-driven negative matrix tests (per-operation, per-field, per-auth)."""

from __future__ import annotations

import pytest

from apiqa.client import ApiClient
from apiqa.negative_matrix import (
    AuthNegativeCase,
    FieldNegativeCase,
    generate_auth_negative_cases,
    generate_field_negative_cases,
)
from sut.app import create_sut_app
from sut.config import SutConfig
from sut.security import create_token

_OPENAPI_SCHEMA = create_sut_app().openapi()
_FIELD_CASES = generate_field_negative_cases(_OPENAPI_SCHEMA)
_AUTH_CASES = generate_auth_negative_cases()


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _resolve_runtime_path(
    client: ApiClient, path: str, user_token: str, admin_token: str
) -> str:
    if "{product_id}" in path:
        items = client.get("/products").json()
        if not items:
            p = client.post(
                "/products",
                json={"name": "Seeded", "category": "cat", "price_cents": 100, "stock": 10},
                headers=_auth_headers(admin_token),
            ).json()
            pid = p["id"]
        else:
            pid = items[0]["id"]
        return path.replace("{product_id}", str(pid))
    if "{order_id}" in path:
        items = client.get("/products").json()
        if not items:
            p_id = client.post(
                "/products",
                json={"name": "Seeded", "category": "cat", "price_cents": 100, "stock": 10},
                headers=_auth_headers(admin_token),
            ).json()["id"]
        else:
            p_id = items[0]["id"]
        o = client.post(
            "/orders",
            json={"product_id": p_id, "quantity": 1},
            headers=_auth_headers(user_token),
        ).json()
        return path.replace("{order_id}", str(o["id"]))
    return path


@pytest.mark.negative
@pytest.mark.parametrize("case", _FIELD_CASES, ids=[c.case_id for c in _FIELD_CASES])
def test_systematic_field_negative_matrix(
    client: ApiClient,
    user_a: dict,
    admin_token: str,
    case: FieldNegativeCase,
) -> None:
    user_tok = user_a["access_token"]
    headers = (
        _auth_headers(admin_token)
        if case.needs_auth == "admin"
        else (_auth_headers(user_tok) if case.needs_auth == "user" else {})
    )
    target_path = (
        case.path_override
        if case.path_override is not None
        else _resolve_runtime_path(client, case.path, user_tok, admin_token)
    )
    resp = client.request(
        case.method.upper(),
        target_path,
        json=case.payload,
        params=case.query_params,
        headers=headers,
    )
    assert resp.status_code in case.expected_statuses, (
        f"{case.case_id} returned {resp.status_code} ({resp.text}), "
        f"expected one of {case.expected_statuses}"
    )


@pytest.mark.security
@pytest.mark.parametrize("case", _AUTH_CASES, ids=[c.case_id for c in _AUTH_CASES])
def test_systematic_auth_negative_matrix(
    client: ApiClient,
    user_a: dict,
    user_b: dict,
    admin_token: str,
    sut_config: SutConfig,
    case: AuthNegativeCase,
) -> None:
    user_tok = user_a["access_token"]
    target_path = _resolve_runtime_path(client, case.path, user_tok, admin_token)

    if case.auth_case == "no_token":
        headers: dict[str, str] = {}
    elif case.auth_case == "malformed_token":
        headers = {"Authorization": "Bearer not.a.valid.jwt"}
    elif case.auth_case == "expired_token":
        exp_cfg = SutConfig(
            jwt_secret=sut_config.jwt_secret,
            jwt_algorithm=sut_config.jwt_algorithm,
            token_ttl_seconds=-60,
        )
        expired_tok = create_token(user_a["user"]["id"], "user", exp_cfg)
        headers = _auth_headers(expired_tok)
    elif case.auth_case == "other_user_token":
        headers = _auth_headers(user_b["access_token"])
    elif case.auth_case == "wrong_role":
        headers = _auth_headers(user_tok)
    else:
        raise ValueError(f"Unknown auth_case: {case.auth_case}")

    resp = client.request(
        case.method.upper(),
        target_path,
        json=case.payload,
        headers=headers,
    )
    assert resp.status_code in case.expected_statuses, (
        f"{case.case_id} returned {resp.status_code} ({resp.text}), "
        f"expected one of {case.expected_statuses}"
    )
