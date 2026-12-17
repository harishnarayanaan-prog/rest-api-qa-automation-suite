"""Targeted tests added after classifying DEV mutation survivors."""

import pytest
from fastapi.testclient import TestClient

from apiqa.builders import SeededDataBuilder
from apiqa.client import ApiClient
from sut.security import LoginRateLimiter

pytestmark = [pytest.mark.regression]


def test_cors_allow_credentials_header(sut_app) -> None:
    with TestClient(sut_app) as tc:
        resp = tc.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-credentials") == "true"


def test_login_invalid_credentials_returns_exact_401(
    client: ApiClient, user_a: dict
) -> None:
    resp = client.post(
        "/auth/login",
        json={"email": user_a["user"]["email"], "password": "WrongPassword!999"},
    )
    assert resp.status_code == 401


@pytest.mark.parametrize(
    "query_param",
    ["min_price_cents=0", "max_price_cents=0"],
    ids=["min_price_zero", "max_price_zero"],
)
def test_products_zero_price_bounds_accepted(client: ApiClient, query_param: str) -> None:
    resp = client.get(f"/products?{query_param}")
    assert resp.status_code == 200


def test_products_default_limit_is_20(
    client: ApiClient, admin_token: str, builder: SeededDataBuilder
) -> None:
    for idx in range(22):
        prod = builder.product_payload(name=f"item-{idx}")
        r = client.post("/products", json=prod, token=admin_token)
        assert r.status_code == 201
    resp = client.get("/products")
    assert resp.status_code == 200
    assert len(resp.json()) == 20


def test_orders_exact_stock_boundary_and_409_over_stock(
    client: ApiClient, admin_token: str, user_a: dict, builder: SeededDataBuilder
) -> None:
    prod_payload = builder.product_payload(name="boundary-item", stock=3)
    prod = client.post("/products", json=prod_payload, token=admin_token)
    assert prod.status_code == 201
    pid = prod.json()["id"]

    # Buying exact remaining stock must succeed and leave stock == 0.
    ok_order = client.post(
        "/orders",
        json={"product_id": pid, "quantity": 3},
        token=user_a["access_token"],
    )
    assert ok_order.status_code == 201

    # Ordering 1 more when stock == 0 must return exact 409.
    over_order = client.post(
        "/orders",
        json={"product_id": pid, "quantity": 1},
        token=user_a["access_token"],
    )
    assert over_order.status_code == 409


def test_orders_default_limit_is_20(
    client: ApiClient, admin_token: str, user_a: dict, builder: SeededDataBuilder
) -> None:
    prod_payload = builder.product_payload(name="bulk-order-item", stock=50)
    prod = client.post("/products", json=prod_payload, token=admin_token)
    assert prod.status_code == 201
    pid = prod.json()["id"]

    for _ in range(22):
        r = client.post(
            "/orders",
            json={"product_id": pid, "quantity": 1},
            token=user_a["access_token"],
        )
        assert r.status_code == 201

    resp = client.get("/orders", token=user_a["access_token"])
    assert resp.status_code == 200
    assert len(resp.json()) == 20


def test_login_rate_limiter_default_max_attempts_is_5() -> None:
    limiter = LoginRateLimiter()
    for _ in range(5):
        assert limiter.check_and_record("user@example.com") is True
    assert limiter.check_and_record("user@example.com") is False
