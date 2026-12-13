"""Input validation, boundary, inert-payload, and OpenAPI contract compliance tests."""

import pytest

from apiqa.client import ApiClient, format_failure
from apiqa.contract import validate_against_openapi


@pytest.mark.negative
@pytest.mark.parametrize(
    ("path", "payload"),
    [
        pytest.param("/products", {"name": "", "category": "Cat", "price_cents": 100, "stock": 1}, id="product_empty_name"),
        pytest.param("/products", {"name": "A", "category": "Cat", "price_cents": 0, "stock": 1}, id="product_zero_price"),
        pytest.param("/products", {"name": "A", "category": "Cat", "price_cents": -5, "stock": 1}, id="product_neg_price"),
        pytest.param("/products", {"name": "A", "category": "Cat", "price_cents": 100, "stock": -1}, id="product_neg_stock"),
        pytest.param("/products", {"name": "A", "category": "Cat", "price_cents": 100, "stock": 1, "extra": 1}, id="product_extra_field"),
        pytest.param("/products", {"name": "A" * 200, "category": "Cat", "price_cents": 100, "stock": 1}, id="product_oversized_name"),
        pytest.param("/orders", {"product_id": 0, "quantity": 1}, id="order_zero_product_id"),
        pytest.param("/orders", {"product_id": 1, "quantity": 0}, id="order_zero_quantity"),
        pytest.param("/orders", {"product_id": 1, "quantity": -1}, id="order_neg_quantity"),
        pytest.param("/orders", {"product_id": 1, "quantity": -999}, id="order_large_neg_quantity"),
        pytest.param("/orders", {"product_id": "abc", "quantity": 1}, id="order_wrong_type"),
        pytest.param("/orders", {"product_id": 1, "quantity": 1, "discount": 99}, id="order_extra_field"),
    ],
)
def test_input_validation_boundaries_and_types(
    client: ApiClient, admin_token: str, path: str, payload: dict
) -> None:
    resp = client.post(path, token=admin_token, json=payload)
    assert resp.status_code == 422, format_failure(resp, "422")


@pytest.mark.negative
def test_wrong_content_type_returns_422(client: ApiClient, admin_token: str) -> None:
    resp = client.post(
        "/products",
        token=admin_token,
        content=b"not-json",
        headers={"Content-Type": "text/plain"},
    )
    assert resp.status_code == 422


@pytest.mark.regression
@pytest.mark.parametrize(
    "weird_name",
    [
        pytest.param("O'Reilly; DROP TABLE products;--", id="sqli_like_inert_string"),
        pytest.param("<script>alert(1)</script>", id="xss_like_inert_string"),
        pytest.param("Sensor α-200 🚀", id="unicode_emoji_string"),
    ],
)
def test_injection_like_and_unicode_strings_stored_as_inert_data(
    client: ApiClient, admin_token: str, weird_name: str
) -> None:
    resp = client.post(
        "/products",
        token=admin_token,
        json={"name": weird_name, "category": "Test", "price_cents": 500, "stock": 3},
    )
    assert resp.status_code in (200, 201)
    assert resp.json()["name"] == weird_name
    assert len(client.get("/products").json()) >= 1


@pytest.mark.contract
def test_openapi_schema_compliance_across_endpoints(
    client: ApiClient, admin_token: str, builder
) -> None:
    spec = client.get("/openapi.json").json()

    r_health = client.get("/health")
    assert r_health.status_code == 200

    u = builder.user_payload("contract")
    r_reg = client.post("/auth/register", json=u)
    assert r_reg.status_code == 201
    validate_against_openapi(spec, "/auth/register", "post", "201", r_reg.json())

    r_login = client.post("/auth/login", json={"email": u["email"], "password": u["password"]})
    assert r_login.status_code == 200
    validate_against_openapi(spec, "/auth/login", "post", "200", r_login.json())
    tok = r_login.json()["access_token"]

    r_prod = client.post("/products", token=admin_token, json=builder.product_payload(stock=5))
    assert r_prod.status_code == 201
    validate_against_openapi(spec, "/products", "post", "201", r_prod.json())

    r_prods = client.get("/products")
    assert r_prods.status_code == 200
    validate_against_openapi(spec, "/products", "get", "200", r_prods.json())

    r_ord = client.post("/orders", token=tok, json={"product_id": r_prod.json()["id"], "quantity": 2})
    assert r_ord.status_code == 201
    validate_against_openapi(spec, "/orders", "post", "201", r_ord.json())

    r_ords = client.get("/orders", token=tok)
    assert r_ords.status_code == 200
    validate_against_openapi(spec, "/orders", "get", "200", r_ords.json())

    r_ord_get = client.get(f"/orders/{r_ord.json()['id']}", token=tok)
    assert r_ord_get.status_code == 200
    validate_against_openapi(spec, "/orders/{order_id}", "get", "200", r_ord_get.json())


@pytest.mark.negative
@pytest.mark.parametrize(
    ("path", "payload"),
    [
        pytest.param("/products", {}, id="product_empty_body"),
        pytest.param("/products", {"name": "A"}, id="product_missing_fields"),
        pytest.param("/orders", {}, id="order_empty_body"),
        pytest.param("/auth/register", {}, id="register_empty_body"),
        pytest.param("/auth/register", {"email": "bad-email", "password": "Password123!"}, id="register_invalid_email"),
        pytest.param("/auth/register", {"email": "ok@example.com", "password": "123"}, id="register_short_password"),
        pytest.param("/auth/register", {"email": "ok@example.com", "password": "Password123!", "extra": "x"}, id="register_extra_field"),
        pytest.param("/auth/login", {}, id="login_empty_body"),
        pytest.param("/auth/login", {"email": "ok@example.com"}, id="login_missing_password"),
    ],
)
def test_additional_payload_validation_422(
    client: ApiClient, admin_token: str, path: str, payload: dict
) -> None:
    tok = admin_token if path in {"/products", "/orders"} else None
    resp = client.post(path, token=tok, json=payload)
    assert resp.status_code == 422, format_failure(resp, "422")


@pytest.mark.negative
@pytest.mark.parametrize(
    ("endpoint", "query"),
    [
        pytest.param("/products", "page=0", id="products_page_zero"),
        pytest.param("/products", "page=-1", id="products_page_negative"),
        pytest.param("/products", "limit=0", id="products_limit_zero"),
        pytest.param("/products", "limit=101", id="products_limit_over_max"),
        pytest.param("/orders", "page=0", id="orders_page_zero"),
        pytest.param("/orders", "page=-1", id="orders_page_negative"),
        pytest.param("/orders", "limit=0", id="orders_limit_zero"),
        pytest.param("/orders", "limit=101", id="orders_limit_over_max"),
    ],
)
def test_pagination_invalid_bounds_return_422(
    client: ApiClient, user_a: dict, endpoint: str, query: str
) -> None:
    tok = user_a["access_token"] if endpoint == "/orders" else None
    resp = client.get(f"{endpoint}?{query}", token=tok)
    assert resp.status_code == 422, format_failure(resp, "422")


@pytest.mark.negative
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        pytest.param("PUT", "/products/999999", {"price_cents": 200}, id="put_unknown_product_404"),
        pytest.param("DELETE", "/products/999999", None, id="delete_unknown_product_404"),
        pytest.param("GET", "/orders/999999", None, id="get_unknown_order_404"),
        pytest.param("POST", "/orders/999999/cancel", None, id="cancel_unknown_order_404"),
    ],
)
def test_unknown_resource_returns_404(
    client: ApiClient, admin_token: str, method: str, path: str, payload: dict | None
) -> None:
    resp = client.request(method, path, token=admin_token, json=payload)
    assert resp.status_code == 404, format_failure(resp, "404")


@pytest.mark.negative
@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("POST", "/health", id="post_health_405"),
        pytest.param("GET", "/products/1", id="get_product_by_id_405"),
        pytest.param("DELETE", "/orders/1", id="delete_order_405"),
    ],
)
def test_method_not_allowed_returns_405(
    client: ApiClient, admin_token: str, method: str, path: str
) -> None:
    resp = client.request(method, path, token=admin_token)
    assert resp.status_code == 405, format_failure(resp, "405")


@pytest.mark.negative
@pytest.mark.parametrize(
    "bad_update",
    [
        pytest.param({"price_cents": 0}, id="update_zero_price"),
        pytest.param({"stock": -1}, id="update_neg_stock"),
        pytest.param({"unknown": 1}, id="update_extra_field"),
    ],
)
def test_put_product_validation_422(
    client: ApiClient, admin_token: str, builder, bad_update: dict
) -> None:
    created = client.post("/products", token=admin_token, json=builder.product_payload()).json()
    resp = client.put(f"/products/{created['id']}", token=admin_token, json=bad_update)
    assert resp.status_code == 422, format_failure(resp, "422")
