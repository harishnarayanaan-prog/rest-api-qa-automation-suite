"""Tests added after the blind round to cover D13-D16 (PATCH, pagination, case-email, pw-change)."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({"price_cents": -100}, id="negative_price"),
        pytest.param({"stock": -5}, id="negative_stock"),
        pytest.param({"unknown_field": "hack"}, id="extra_field"),
    ],
)
def test_patch_product_enforces_validation(
    client, admin_token: str, builder, payload: dict
) -> None:
    """D13: PATCH /products/{id} must enforce Pydantic bounds and forbid extra fields."""
    prod = client.request(
        "POST",
        "/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=builder.product_payload(name="PatchWidget", price_cents=500, stock=10),
    ).json()
    resp = client.request(
        "PATCH",
        f"/products/{prod['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=payload,
    )
    assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}"


def test_pagination_ordering_stable_no_repeats_or_vanishing(
    client, admin_token: str, builder
) -> None:
    """D14: Paginated /products slices must not repeat or drop items across pages."""
    created_ids: list[int] = []
    for i in range(6):
        r = client.request(
            "POST",
            "/products",
            headers={"Authorization": f"Bearer {admin_token}"},
            json=builder.product_payload(name=f"PageStable_{i}", category="SameCat", price_cents=100),
        )
        assert r.status_code == 201
        created_ids.append(r.json()["id"])

    p1 = [item["id"] for item in client.request("GET", "/products?page=1&limit=3").json()]
    p2 = [item["id"] for item in client.request("GET", "/products?page=2&limit=3").json()]
    assert len(p1) == 3 and len(p2) == 3
    assert set(p1).isdisjoint(set(p2))
    assert set(p1) | set(p2) == set(created_ids)


def test_email_uniqueness_is_case_insensitive(client) -> None:
    """D15: Registering the same email with different casing must return 409."""
    r1 = client.request(
        "POST",
        "/auth/register",
        json={"email": "CaseUser@Example.COM", "username": "caseuser1", "password": "StrongPass!123"},
    )
    assert r1.status_code == 201
    r2 = client.request(
        "POST",
        "/auth/register",
        json={"email": "caseuser@example.com", "username": "caseuser2", "password": "StrongPass!123"},
    )
    assert r2.status_code == 409


def test_token_invalidated_after_password_change(client) -> None:
    """D16: Tokens issued before password change must be rejected with 401."""
    reg = client.request(
        "POST",
        "/auth/register",
        json={"email": "pwchange@example.com", "username": "pwuser", "password": "OldPass!1234"},
    )
    assert reg.status_code == 201
    old_token = reg.json()["access_token"]

    chg = client.request(
        "POST",
        "/auth/change-password",
        headers={"Authorization": f"Bearer {old_token}"},
        json={"current_password": "OldPass!1234", "new_password": "NewPass!5678"},
    )
    assert chg.status_code == 200

    me_old = client.request(
        "GET", "/auth/me", headers={"Authorization": f"Bearer {old_token}"}
    )
    assert me_old.status_code == 401


def test_orders_invalid_status_filter_rejected(client, user_a: dict) -> None:
    """D18: GET /orders?status=invalid must return 422 rather than silently returning all orders."""
    resp = client.request(
        "GET",
        "/orders?status=not_a_real_status",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
    )
    assert resp.status_code == 422, f"Expected 422, got {resp.status_code}: {resp.text}"


def test_order_total_exact_integer_cents_no_float_drift(
    client, admin_token: str, user_a: dict, builder
) -> None:
    """D19: Order total_cents must equal exact integer price_cents * quantity without float drift."""
    prod = client.request(
        "POST",
        "/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=builder.product_payload(name="FloatTrap", price_cents=113, stock=10),
    ).json()
    order = client.request(
        "POST",
        "/orders",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
        json={"product_id": prod["id"], "quantity": 3},
    )
    assert order.status_code == 201
    assert order.json()["total_cents"] == 339


def test_method_override_header_cannot_bypass_admin_authz(
    client, admin_token: str, user_a: dict, builder
) -> None:
    """D20: X-HTTP-Method-Override header must never bypass admin role authorization on DELETE."""
    prod = client.request(
        "POST",
        "/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=builder.product_payload(name="ProtectedItem", price_cents=500, stock=5),
    ).json()
    resp = client.request(
        "DELETE",
        f"/products/{prod['id']}",
        headers={
            "Authorization": f"Bearer {user_a['access_token']}",
            "X-HTTP-Method-Override": "GET",
        },
    )
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"
