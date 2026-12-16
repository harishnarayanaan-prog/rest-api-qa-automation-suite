"""Invariant and Hypothesis stateful tests for the Orders SUT API."""

from __future__ import annotations

import tempfile
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import Bundle, RuleBasedStateMachine, initialize, invariant, rule

from apiqa.builders import SeededDataBuilder
from apiqa.client import ApiClient
from apiqa.config import ApiQaConfig
from sut.app import create_sut_app
from sut.config import SutConfig, parse_defects
from sut.security import create_token, hash_password


def _make_isolated_env() -> tuple[TestClient, ApiClient, str, str, str, tempfile.TemporaryDirectory[str]]:
    tmp = tempfile.TemporaryDirectory()
    cfg = SutConfig(
        db_path=str(Path(tmp.name) / "stateful.db"),
        defects=parse_defects(),
        rate_limit_max_attempts=50,
        rate_limit_window_seconds=60.0,
    )
    app = create_sut_app(cfg)
    tc = TestClient(app, raise_server_exceptions=False)
    tc.__enter__()
    api = ApiClient(ApiQaConfig(base_url="http://127.0.0.1:8000"), client=tc)

    with app.state.db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, username, password_hash, role, created_at) "
            "VALUES (?, ?, ?, 'admin', '2026-12-13T00:00:00Z')",
            ("admin_sf@example.com", "admin_sf", hash_password("AdminPass123!")),
        )
        admin_tok = create_token(cur.lastrowid, "admin", cfg)

    builder = SeededDataBuilder(seed=101)
    ua = builder.user_payload("alice_sf")
    ub = builder.user_payload("bob_sf")
    tok_a = api.post("/auth/register", json=ua).json()["access_token"]
    tok_b = api.post("/auth/register", json=ub).json()["access_token"]
    return tc, api, admin_tok, tok_a, tok_b, tmp


class OrdersApiStateMachine(RuleBasedStateMachine):
    """Stateful Hypothesis machine verifying stock conservation, totals, and isolation."""

    products = Bundle("products")
    orders = Bundle("orders")

    def __init__(self) -> None:
        super().__init__()
        self._tc, self._api, self._admin_tok, self._tok_a, self._tok_b, self._tmp = _make_isolated_env()
        self._expected_stock: dict[int, int] = {}
        self._product_prices: dict[int, int] = {}
        self._order_info: dict[int, tuple[int, int, str, str]] = {}  # id -> (prod_id, qty, status, owner_tok)

    def teardown(self) -> None:
        self._tc.__exit__(None, None, None)
        self._tmp.cleanup()

    @initialize(target=products)
    def seed_product(self) -> int:
        r = self._api.post(
            "/products",
            headers={"Authorization": f"Bearer {self._admin_tok}"},
            json={"name": "Widget-Init", "category": "gadgets", "price_cents": 1999, "stock": 25},
        )
        assert r.status_code == 201
        pid = r.json()["id"]
        self._expected_stock[pid] = 25
        self._product_prices[pid] = 1999
        return pid

    @rule(
        target=products,
        price=st.sampled_from([101, 555, 999, 1500, 2501]),
        stock=st.integers(min_value=5, max_value=30),
    )
    def create_product(self, price: int, stock: int) -> int:
        r = self._api.post(
            "/products",
            headers={"Authorization": f"Bearer {self._admin_tok}"},
            json={"name": f"Item-{price}", "category": "electronics", "price_cents": price, "stock": stock},
        )
        assert r.status_code == 201
        pid = r.json()["id"]
        self._expected_stock[pid] = stock
        self._product_prices[pid] = price
        return pid

    @rule(target=orders, pid=products, qty=st.integers(min_value=1, max_value=4), use_a=st.booleans())
    def create_order(self, pid: int, qty: int, use_a: bool) -> int | None:
        tok = self._tok_a if use_a else self._tok_b
        r = self._api.post(
            "/orders",
            headers={"Authorization": f"Bearer {tok}"},
            json={"product_id": pid, "quantity": qty},
        )
        if self._expected_stock[pid] < qty:
            assert r.status_code == 409
            return None
        assert r.status_code == 201
        data = r.json()
        expected_total = int(
            (Decimal(self._product_prices[pid]) * Decimal(qty)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        assert data["total_cents"] == expected_total
        assert datetime.fromisoformat(data["created_at"]).tzinfo is not None
        self._expected_stock[pid] -= qty
        self._order_info[data["id"]] = (pid, qty, "confirmed", tok)
        return data["id"]

    @rule(oid=orders)
    def cancel_or_recancel_order(self, oid: int | None) -> None:
        if oid is None or oid not in self._order_info:
            return
        pid, qty, status, tok = self._order_info[oid]
        r = self._api.post(f"/orders/{oid}/cancel", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200
        assert r.json()["status"] == "cancelled"
        if status != "cancelled":
            self._expected_stock[pid] += qty
            self._order_info[oid] = (pid, qty, "cancelled", tok)

    @invariant()
    def check_stock_conservation_and_isolation(self) -> None:
        r_prods = self._api.get("/products", params={"limit": 100})
        assert r_prods.status_code == 200
        for p in r_prods.json():
            assert p["stock"] == self._expected_stock[p["id"]]

        # Isolation: user A only sees user A's orders
        r_a = self._api.get(
            "/orders", headers={"Authorization": f"Bearer {self._tok_a}"}, params={"limit": 100}
        )
        assert r_a.status_code == 200
        a_ids = {o["id"] for o in r_a.json()}
        expected_a = {oid for oid, (_, _, _, t) in self._order_info.items() if t == self._tok_a}
        assert a_ids == expected_a


@pytest.mark.slow
def test_stateful_orders_machine() -> None:
    OrdersApiStateMachine.TestCase.settings = settings(
        max_examples=12,
        stateful_step_count=10,
        derandomize=True,
        deadline=None,
    )
    OrdersApiStateMachine.TestCase().runTest()


def test_invariant_order_total_decimal_rounding(client: ApiClient, admin_token: str, user_a: dict) -> None:
    for price in (101, 255, 999, 1235):
        prod = client.post(
            "/products",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"name": f"P-{price}", "category": "books", "price_cents": price, "stock": 10},
        ).json()
        for qty in (1, 3):
            order = client.post(
                "/orders",
                headers={"Authorization": f"Bearer {user_a['access_token']}"},
                json={"product_id": prod["id"], "quantity": qty},
            ).json()
            expected = int((Decimal(price) * Decimal(qty)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            assert order["total_cents"] == expected


def test_invariant_stock_conservation_repeated_cancel(
    client: ApiClient, admin_token: str, user_a: dict
) -> None:
    prod = client.post(
        "/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "StockItem", "category": "books", "price_cents": 500, "stock": 10},
    ).json()
    order = client.post(
        "/orders",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
        json={"product_id": prod["id"], "quantity": 4},
    ).json()
    # Cancel twice: second cancel must NOT restock again
    assert (
        client.post(
            f"/orders/{order['id']}/cancel", headers={"Authorization": f"Bearer {user_a['access_token']}"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/orders/{order['id']}/cancel", headers={"Authorization": f"Bearer {user_a['access_token']}"}
        ).status_code
        == 200
    )
    prods = {p["id"]: p for p in client.get("/products", params={"limit": 100}).json()}
    assert prods[prod["id"]]["stock"] == 10


def test_invariant_pagination_union_and_price_filter_boundaries(client: ApiClient, admin_token: str) -> None:
    prices = [100, 200, 300, 400, 500]
    created_ids: list[int] = []
    for p in prices:
        r = client.post(
            "/products",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"name": f"Filt-{p}", "category": "filt", "price_cents": p, "stock": 5},
        )
        assert r.status_code == 201
        created_ids.append(r.json()["id"])

    # Pagination union == full set, no duplicates
    p1 = client.get("/products", params={"category": "filt", "page": 1, "limit": 2}).json()
    p2 = client.get("/products", params={"category": "filt", "page": 2, "limit": 2}).json()
    p3 = client.get("/products", params={"category": "filt", "page": 3, "limit": 2}).json()
    paged_ids = [x["id"] for x in p1 + p2 + p3]
    assert len(paged_ids) == len(set(paged_ids)) == 5
    assert set(paged_ids) == set(created_ids)

    # Boundary-inclusive price filter
    filtered = client.get(
        "/products", params={"category": "filt", "min_price_cents": 200, "max_price_cents": 400}
    ).json()
    got_prices = sorted(x["price_cents"] for x in filtered)
    assert got_prices == [200, 300, 400]


def test_invariant_user_isolation_and_timestamps(client: ApiClient, user_a: dict, user_b: dict) -> None:
    r_users = client.get("/users", headers={"Authorization": f"Bearer {user_a['access_token']}"})
    assert r_users.status_code == 200
    for u in r_users.json():
        assert datetime.fromisoformat(u["created_at"]).tzinfo is not None
        if u["id"] != user_a["user"]["id"]:
            assert "email" not in u


@pytest.mark.parametrize(
    "header_name",
    ["X-HTTP-Method-Override", "X-Method-Override", "X-HTTP-Method"],
    ids=["x_http_method_override", "x_method_override", "x_http_method"],
)
def test_invariant_method_override_never_bypasses_authz(
    client: ApiClient, admin_token: str, user_a: dict, header_name: str
) -> None:
    prod = client.post(
        "/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Protected", "category": "sec", "price_cents": 500, "stock": 5},
    ).json()
    r = client.delete(
        f"/products/{prod['id']}",
        headers={"Authorization": f"Bearer {user_a['access_token']}", header_name: "GET"},
    )
    assert r.status_code == 403


def test_invariant_safe_method_idempotency(client: ApiClient, admin_token: str) -> None:
    client.post(
        "/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Idemp", "category": "cat", "price_cents": 300, "stock": 5},
    )
    r1 = client.get("/products", params={"limit": 50}).json()
    r2 = client.get("/products", params={"limit": 50}).json()
    assert r1 == r2
