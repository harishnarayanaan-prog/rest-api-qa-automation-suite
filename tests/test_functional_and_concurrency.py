"""Smoke, functional regression, pagination, filtering, idempotency, concurrency, and latency tests."""

import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from apiqa.client import ApiClient, format_failure


@pytest.mark.smoke
def test_health_and_create_status_codes_are_201(
    client: ApiClient, admin_token: str, builder
) -> None:
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["demo_sut"] is True

    r_reg = client.post("/auth/register", json=builder.user_payload("smoke"))
    assert r_reg.status_code == 201, format_failure(r_reg, "201")
    tok = r_reg.json()["access_token"]

    r_prod = client.post("/products", token=admin_token, json=builder.product_payload(stock=4))
    assert r_prod.status_code == 201, format_failure(r_prod, "201")

    r_ord = client.post("/orders", token=tok, json={"product_id": r_prod.json()["id"], "quantity": 1})
    assert r_ord.status_code == 201, format_failure(r_ord, "201")


@pytest.mark.regression
def test_pagination_exact_slices(client: ApiClient, admin_token: str, user_a: dict, builder) -> None:
    created_ids = []
    for i in range(5):
        r = client.post(
            "/products",
            token=admin_token,
            json=builder.product_payload(name=f"Item {i}", stock=10),
        )
        created_ids.append(r.json()["id"])

    p1 = [p["id"] for p in client.get("/products?page=1&limit=2").json()]
    p2 = [p["id"] for p in client.get("/products?page=2&limit=2").json()]
    p3 = [p["id"] for p in client.get("/products?page=3&limit=2").json()]
    assert p1 == created_ids[0:2]
    assert p2 == created_ids[2:4]
    assert p3 == created_ids[4:5]

    # Orders pagination
    ord_ids = []
    for _ in range(3):
        o = client.post(
            "/orders", token=user_a["access_token"], json={"product_id": created_ids[0], "quantity": 1}
        ).json()
        ord_ids.append(o["id"])
    op1 = [o["id"] for o in client.get("/orders?page=1&limit=2", token=user_a["access_token"]).json()]
    op2 = [o["id"] for o in client.get("/orders?page=2&limit=2", token=user_a["access_token"]).json()]
    assert op1 == ord_ids[0:2]
    assert op2 == ord_ids[2:3]


@pytest.mark.regression
def test_filtering_case_insensitive_and_sort_order(
    client: ApiClient, admin_token: str, builder
) -> None:
    client.post("/products", token=admin_token, json=builder.product_payload(name="Low", category="Sensors", price_cents=100))
    client.post("/products", token=admin_token, json=builder.product_payload(name="High", category="Sensors", price_cents=900))
    client.post("/products", token=admin_token, json=builder.product_payload(name="Other", category="Cables", price_cents=500))

    lower_res = client.get("/products?category=sensors&sort=id_asc").json()
    assert [p["name"] for p in lower_res] == ["Low", "High"]

    desc_res = client.get("/products?category=SENSORS&sort=price_desc").json()
    assert [p["name"] for p in desc_res] == ["High", "Low"]


@pytest.mark.regression
def test_cancel_order_idempotent_and_unsafe_methods(
    client: ApiClient, admin_token: str, user_a: dict, builder
) -> None:
    prod = client.post("/products", token=admin_token, json=builder.product_payload(stock=5)).json()
    order = client.post(
        "/orders", token=user_a["access_token"], json={"product_id": prod["id"], "quantity": 2}
    ).json()

    c1 = client.post(f"/orders/{order['id']}/cancel", token=user_a["access_token"])
    c2 = client.post(f"/orders/{order['id']}/cancel", token=user_a["access_token"])
    assert c1.status_code == 200 and c2.status_code == 200
    assert c1.json()["status"] == "cancelled"

    prods = client.get("/products").json()
    assert prods[0]["stock"] == 5

    # Unsafe method on /health -> 405
    assert client.delete("/health").status_code == 405


@pytest.mark.slow
def test_concurrent_order_creation_never_oversells_stock(
    client: ApiClient, admin_token: str, user_a: dict, builder
) -> None:
    prod = client.post("/products", token=admin_token, json=builder.product_payload(stock=3)).json()
    tok = user_a["access_token"]

    def place_one(_idx: int) -> int:
        return client.post("/orders", token=tok, json={"product_id": prod["id"], "quantity": 1}).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(place_one, range(8)))

    created = sum(1 for s in statuses if s in (200, 201))
    conflicts = sum(1 for s in statuses if s == 409)
    assert created == 3, f"Expected 3 orders created, got {statuses}"
    assert conflicts == 5

    prods = client.get("/products").json()
    target = next(p for p in prods if p["id"] == prod["id"])
    assert target["stock"] == 0


@pytest.mark.slow
def test_informational_latency_p50_p95(client: ApiClient) -> None:
    latencies_ms: list[float] = []
    for _ in range(20):
        t0 = time.perf_counter()
        r = client.get("/health")
        assert r.status_code == 200
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    p50 = statistics.median(latencies_ms)
    p95 = sorted(latencies_ms)[int(0.95 * len(latencies_ms)) - 1]
    assert p50 >= 0.0 and p95 >= p50
