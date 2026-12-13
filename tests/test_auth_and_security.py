"""Security, authentication, authorization, BOLA, rate-limit, CORS, and safety tests."""

import base64
import json
import logging

import pytest

from apiqa.client import ApiClient, format_failure
from apiqa.config import validate_base_url
from sut.config import SutConfig
from sut.security import create_token


def _make_alg_none_token(user_id: int) -> str:
    header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": str(user_id), "role": "admin", "exp": 9999999999}).encode()
    ).rstrip(b"=").decode()
    return f"{header}.{payload}."


@pytest.mark.security
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        pytest.param("GET", "/auth/me", None, id="auth_me"),
        pytest.param("POST", "/products", {"name": "X", "category": "Cat", "price_cents": 100, "stock": 1}, id="create_product"),
        pytest.param("PUT", "/products/1", {"name": "Y"}, id="update_product"),
        pytest.param("DELETE", "/products/1", None, id="delete_product"),
        pytest.param("POST", "/orders", {"product_id": 1, "quantity": 1}, id="create_order"),
        pytest.param("GET", "/orders", None, id="list_orders"),
        pytest.param("GET", "/orders/1", None, id="get_order"),
        pytest.param("POST", "/orders/1/cancel", None, id="cancel_order"),
    ],
)
@pytest.mark.parametrize(
    "token_mode",
    [
        pytest.param("missing", id="missing_token"),
        pytest.param("malformed", id="malformed_token"),
        pytest.param("expired", id="expired_token"),
        pytest.param("tampered", id="tampered_token"),
        pytest.param("alg_none", id="alg_none_token"),
    ],
)
def test_protected_endpoints_reject_invalid_tokens(
    client: ApiClient,
    sut_config: SutConfig,
    user_a: dict,
    method: str,
    path: str,
    body: dict | None,
    token_mode: str,
) -> None:
    if token_mode == "missing":
        tok = None
    elif token_mode == "malformed":
        tok = "not.a.jwt"
    elif token_mode == "expired":
        tok = create_token(user_a["user"]["id"], "user", sut_config, ttl_seconds=-30)
    elif token_mode == "tampered":
        tok = user_a["access_token"][:-4] + "XXXX"
    else:
        tok = _make_alg_none_token(user_a["user"]["id"])

    resp = client.request(method, path, token=tok, json=body)
    assert resp.status_code == 401, format_failure(resp, "401")


@pytest.mark.security
@pytest.mark.parametrize(
    ("role", "method", "path", "body", "expected_status"),
    [
        pytest.param("anon", "GET", "/products", None, 200, id="anon_list_products_200"),
        pytest.param("anon", "POST", "/products", {"name": "A", "category": "C", "price_cents": 100, "stock": 1}, 401, id="anon_create_product_401"),
        pytest.param("anon", "DELETE", "/products/1", None, 401, id="anon_delete_product_401"),
        pytest.param("user", "POST", "/products", {"name": "A", "category": "C", "price_cents": 100, "stock": 1}, 403, id="user_create_product_403"),
        pytest.param("user", "PUT", "/products/1", {"name": "B"}, 403, id="user_update_product_403"),
        pytest.param("user", "DELETE", "/products/1", None, 403, id="user_delete_product_403"),
        pytest.param("admin", "POST", "/products", {"name": "A", "category": "C", "price_cents": 100, "stock": 5}, 201, id="admin_create_product_201"),
    ],
)
def test_authorization_role_matrix(
    client: ApiClient,
    admin_token: str,
    user_a: dict,
    role: str,
    method: str,
    path: str,
    body: dict | None,
    expected_status: int,
) -> None:
    tok = None if role == "anon" else (user_a["access_token"] if role == "user" else admin_token)
    resp = client.request(method, path, token=tok, json=body)
    assert resp.status_code == expected_status, format_failure(resp, str(expected_status))


@pytest.mark.security
def test_bola_prevents_reading_or_cancelling_another_users_order(
    client: ApiClient, admin_token: str, user_a: dict, user_b: dict, builder
) -> None:
    p = client.post("/products", token=admin_token, json=builder.product_payload(stock=5)).json()
    order = client.post(
        "/orders", token=user_a["access_token"], json={"product_id": p["id"], "quantity": 1}
    ).json()

    r_get = client.get(f"/orders/{order['id']}", token=user_b["access_token"])
    assert r_get.status_code == 403, format_failure(r_get, "403")

    r_cancel = client.post(f"/orders/{order['id']}/cancel", token=user_b["access_token"])
    assert r_cancel.status_code == 403, format_failure(r_cancel, "403")


@pytest.mark.security
@pytest.mark.parametrize("attempted_role", ["admin", "superuser"])
def test_mass_assignment_role_rejected_at_registration(
    client: ApiClient, builder, attempted_role: str
) -> None:
    payload = {**builder.user_payload("mallory"), "role": attempted_role}
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code == 422, format_failure(resp, "422")


@pytest.mark.security
def test_excessive_data_exposure_never_returns_password_hash(
    client: ApiClient, builder, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    u = builder.user_payload("clean")
    r_reg = client.post("/auth/register", json=u)
    assert r_reg.status_code in (200, 201)
    assert "password_hash" not in r_reg.json()["user"]

    r_login = client.post("/auth/login", json={"email": u["email"], "password": u["password"]})
    assert r_login.status_code == 200
    assert "password_hash" not in r_login.json()["user"]

    tok = r_login.json()["access_token"]
    r_me = client.get("/auth/me", token=tok)
    assert r_me.status_code == 200
    assert "password_hash" not in r_me.json()

    # Assert secrets never appear in apiqa client logs
    assert u["password"] not in caplog.text
    assert tok not in caplog.text


@pytest.mark.security
def test_login_rate_limit_triggers_429(client: ApiClient, user_a: dict) -> None:
    email = user_a["user"]["email"]
    statuses = [
        client.post("/auth/login", json={"email": email, "password": "WrongPassword!"}).status_code
        for _ in range(7)
    ]
    assert 429 in statuses


@pytest.mark.security
def test_error_response_never_leaks_stack_trace(client: ApiClient) -> None:
    resp = client.get("/debug/boom")
    assert resp.status_code == 500
    assert "traceback" not in resp.text.lower()
    assert "File \"" not in resp.text


@pytest.mark.security
@pytest.mark.parametrize(
    ("origin", "allowed"),
    [
        pytest.param("http://localhost:5173", True, id="cors_allow_vite"),
        pytest.param("https://evil.example", False, id="cors_deny_external"),
    ],
)
def test_cors_allow_and_deny(client: ApiClient, origin: str, allowed: bool) -> None:
    resp = client.get("/health", headers={"Origin": origin})
    assert resp.status_code == 200
    if allowed:
        assert resp.headers.get("access-control-allow-origin") == origin
    else:
        assert "access-control-allow-origin" not in resp.headers


@pytest.mark.security
@pytest.mark.parametrize(
    ("url", "allow_remote", "should_pass"),
    [
        pytest.param("http://127.0.0.1:8000", False, True, id="allow_127_0_0_1"),
        pytest.param("http://localhost:8000", False, True, id="allow_localhost"),
        pytest.param("https://api.example.com", False, False, id="refuse_remote_by_default"),
        pytest.param("https://api.example.com", True, True, id="allow_remote_with_flag"),
    ],
)
def test_framework_refuses_non_local_urls_unless_allow_remote(
    url: str, allow_remote: bool, should_pass: bool
) -> None:
    if should_pass:
        assert validate_base_url(url, allow_remote=allow_remote) == url
    else:
        with pytest.raises(ValueError, match="ALLOW_REMOTE=1"):
            validate_base_url(url, allow_remote=allow_remote)
