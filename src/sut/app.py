"""FastAPI demo 'orders' API (SUT) with 12 switchable seeded defects (D01-D12)."""

from __future__ import annotations

import time
import traceback
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from sut.config import SutConfig
from sut.db import SutDatabase
from sut.schemas import (
    LoginRequest,
    OrderCreate,
    OrderOut,
    PasswordChangeRequest,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    RegisterRequest,
    TokenOut,
)
from sut.security import (
    LoginRateLimiter,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)

_bearer = HTTPBearer(auto_error=False)


def _utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


def create_sut_app(config: SutConfig | None = None) -> FastAPI:
    """Create demo SUT FastAPI app with optional seeded defects via config.defects."""
    cfg = config or SutConfig()
    db = SutDatabase(cfg.db_path)
    limiter = LoginRateLimiter(
        max_attempts=cfg.rate_limit_max_attempts,
        window_seconds=cfg.rate_limit_window_seconds,
    )

    app = FastAPI(title="Demo Orders SUT API", version="0.1.0")
    app.state.cfg = cfg
    app.state.db = db

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def _unhandled_exc_handler(_request: Request, exc: Exception) -> JSONResponse:
        if "D11" in cfg.defects:
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal error", "traceback": traceback.format_exc()},
            )
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    def get_current_user(
        creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> dict[str, Any]:
        if creds is None or creds.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )
        payload = decode_token(creds.credentials, cfg)
        user_id = int(payload["sub"])
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="User not found")
        if "D16" not in cfg.defects and int(payload.get("ver", 0)) != int(row["token_version"]):
            raise HTTPException(status_code=401, detail="Token invalidated")
        return dict(row)

    def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Admin role required")
        return user

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "demo_sut": True,
            "active_defects": sorted(cfg.defects),
        }

    @app.get("/debug/boom")
    def debug_boom() -> dict[str, str]:
        """Endpoint used to test D11 stack-trace leakage on unhandled errors."""
        if "D11" in cfg.defects:
            raise RuntimeError("Simulated unhandled SUT crash for D11")
        raise HTTPException(status_code=500, detail="Internal server error")

    @app.post("/auth/register", response_model=TokenOut, status_code=201)
    def register(body: RegisterRequest, response: Response) -> TokenOut:
        if "D01" in cfg.defects:
            response.status_code = 200

        extra = body.model_extra or {}
        if "D07" not in cfg.defects and extra:
            raise HTTPException(status_code=422, detail="Extra fields are forbidden")

        assigned_role = "user"
        if "D07" in cfg.defects and "role" in extra:
            assigned_role = str(extra["role"])

        email = body.email.strip() if "D15" in cfg.defects else body.email.strip().lower()
        pw_hash = hash_password(body.password)
        now = _utcnow_iso()
        with db.connect() as conn:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing is not None:
                raise HTTPException(status_code=409, detail="Email already registered")
            cur = conn.execute(
                "INSERT INTO users (email, username, password_hash, role, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, body.username.strip(), pw_hash, assigned_role, now),
            )
            user_id = cur.lastrowid
            row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

        token = create_token(
            user_id, assigned_role, cfg, token_version=int(row["token_version"])
        )
        user_payload: dict[str, Any] = {
            "id": row["id"],
            "email": row["email"],
            "username": row["username"],
            "role": row["role"],
            "created_at": row["created_at"],
        }
        if "D08" in cfg.defects:
            user_payload["password_hash"] = row["password_hash"]
        return TokenOut(access_token=token, user=user_payload)

    @app.post("/auth/login", response_model=TokenOut)
    def login(body: LoginRequest) -> TokenOut:
        email = body.email.strip().lower()
        if "D12" not in cfg.defects and not limiter.check_and_record(email):
            raise HTTPException(status_code=429, detail="Too many login attempts")

        with db.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row is None or not verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        user = dict(row)
        token = create_token(user["id"], user["role"], cfg, token_version=int(user["token_version"]))
        user_payload: dict[str, Any] = {
            "id": user["id"],
            "email": user["email"],
            "username": user["username"],
            "role": user["role"],
            "created_at": user["created_at"],
        }
        if "D08" in cfg.defects:
            user_payload["password_hash"] = user["password_hash"]
        return TokenOut(access_token=token, user=user_payload)

    @app.post("/auth/change-password")
    def change_password(
        body: PasswordChangeRequest,
        user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not verify_password(body.current_password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Current password is incorrect")
        new_hash = hash_password(body.new_password)
        with db.connect() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, token_version = token_version + 1 WHERE id = ?",
                (new_hash, user["id"]),
            )
        return {"changed": True}

    @app.get("/auth/me")
    def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": user["id"],
            "email": user["email"],
            "username": user["username"],
            "role": user["role"],
            "created_at": user["created_at"],
        }
        if "D08" in cfg.defects:
            payload["password_hash"] = user["password_hash"]
        return payload

    @app.get("/users")
    def list_users(user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id, email, username, role, created_at FROM users ORDER BY id ASC"
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item: dict[str, Any] = {
                "id": r["id"],
                "username": r["username"],
                "role": r["role"],
                "created_at": r["created_at"],
            }
            if "D24" in cfg.defects or user["role"] == "admin" or r["id"] == user["id"]:
                item["email"] = r["email"]
            out.append(item)
        return out

    @app.get("/products", response_model=list[ProductOut])
    def list_products(
        page: int = Query(default=1, ge=1),
        limit: int = Query(default=20, ge=1, le=100),
        category: str | None = Query(default=None),
        min_price_cents: int | None = Query(default=None, ge=0),
        max_price_cents: int | None = Query(default=None, ge=0),
        sort: str = Query(default="id_asc"),
    ) -> list[ProductOut]:
        offset = (page - 1) * limit
        if "D02" in cfg.defects:
            offset = (page - 1) * limit + 1

        query = "SELECT * FROM products WHERE 1=1"
        params: list[Any] = []
        if category is not None:
            if "D10" in cfg.defects:
                query += " AND category = ?"
                params.append(category)
            else:
                query += " AND LOWER(category) = LOWER(?)"
                params.append(category.strip())
        if min_price_cents is not None:
            query += " AND price_cents >= ?"
            params.append(min_price_cents)
        if max_price_cents is not None:
            op = "<" if "D22" in cfg.defects else "<="
            query += f" AND price_cents {op} ?"
            params.append(max_price_cents)

        if "D14" in cfg.defects:
            query += f" ORDER BY category ASC, ((id * 7 + {int(page)} * 3) % 11) ASC"
        elif "D10" in cfg.defects:
            query += " ORDER BY id DESC"
        elif sort == "price_desc":
            query += " ORDER BY price_cents DESC, id ASC"
        else:
            query += " ORDER BY id ASC"

        query += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with db.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [ProductOut(**dict(r)) for r in rows]

    @app.post("/products", response_model=ProductOut, status_code=201)
    def create_product(
        body: ProductCreate,
        response: Response,
        _admin: dict[str, Any] = Depends(require_admin),
    ) -> ProductOut:
        if "D01" in cfg.defects:
            response.status_code = 200
        now = _utcnow_iso()
        with db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO products (name, category, price_cents, stock, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (body.name.strip(), body.category.strip(), body.price_cents, body.stock, now),
            )
            row = conn.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
        return ProductOut(**dict(row))

    @app.put("/products/{product_id}", response_model=ProductOut)
    def update_product(
        product_id: int,
        body: ProductUpdate,
        _admin: dict[str, Any] = Depends(require_admin),
    ) -> ProductOut:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Product not found")
            name = body.name.strip() if body.name is not None else row["name"]
            price = body.price_cents if body.price_cents is not None else row["price_cents"]
            stock = body.stock if body.stock is not None else row["stock"]
            conn.execute(
                "UPDATE products SET name = ?, price_cents = ?, stock = ? WHERE id = ?",
                (name, price, stock, product_id),
            )
            updated = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return ProductOut(**dict(updated))

    @app.patch("/products/{product_id}", response_model=ProductOut)
    async def patch_product(
        product_id: int,
        request: Request,
        _admin: dict[str, Any] = Depends(require_admin),
    ) -> ProductOut:
        raw_body = await request.json()
        if "D13" in cfg.defects:
            payload = raw_body if isinstance(raw_body, dict) else {}
        else:
            try:
                parsed = ProductUpdate.model_validate(raw_body)
            except ValidationError as exc:
                raise HTTPException(status_code=422, detail=exc.errors()) from exc
            payload = parsed.model_dump(exclude_unset=True)
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Product not found")
            name = (
                str(payload["name"]).strip()
                if payload.get("name") is not None
                else row["name"]
            )
            price = payload["price_cents"] if payload.get("price_cents") is not None else row["price_cents"]
            stock = payload["stock"] if payload.get("stock") is not None else row["stock"]
            conn.execute(
                "UPDATE products SET name = ?, price_cents = ?, stock = ? WHERE id = ?",
                (name, price, stock, product_id),
            )
            updated = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return ProductOut(**dict(updated))

    @app.delete("/products/{product_id}")
    def delete_product(
        product_id: int,
        request: Request,
        creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> dict[str, Any]:
        if "D03" not in cfg.defects:
            user = get_current_user(creds)
            if not ("D20" in cfg.defects and request.headers.get("x-http-method-override")):
                require_admin(user)
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Product not found")
            conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return {"deleted": True, "product_id": product_id}

    @app.post("/orders", response_model=OrderOut, status_code=201)
    def create_order(
        body: OrderCreate,
        response: Response,
        user: dict[str, Any] = Depends(get_current_user),
    ) -> OrderOut:
        if "D01" in cfg.defects:
            response.status_code = 200
        if "D05" not in cfg.defects and body.quantity <= 0:
            raise HTTPException(status_code=422, detail="Quantity must be positive")

        now = _utcnow_iso()
        if "D06" in cfg.defects:
            # Non-atomic read-then-write race
            with db.connect() as conn:
                prod = conn.execute(
                    "SELECT * FROM products WHERE id = ?", (body.product_id,)
                ).fetchone()
                if prod is None:
                    raise HTTPException(status_code=404, detail="Product not found")
                if prod["stock"] < body.quantity:
                    raise HTTPException(status_code=409, detail="Insufficient stock")
                new_stock = prod["stock"] - body.quantity
            time.sleep(0.02)
            with db.connect() as conn:
                conn.execute(
                    "UPDATE products SET stock = ? WHERE id = ?", (new_stock, body.product_id)
                )
                total = (
                int((prod["price_cents"] / 100.0) * body.quantity * 100)
                if "D19" in cfg.defects
                else prod["price_cents"] * body.quantity
            )
            if "D23" in cfg.defects and total % 2 == 1:
                total -= 1
                cur = conn.execute(
                    "INSERT INTO orders (user_id, product_id, quantity, total_cents, status, created_at) "
                    "VALUES (?, ?, ?, ?, 'confirmed', ?)",
                    (user["id"], body.product_id, body.quantity, total, now),
                )
                order_row = conn.execute(
                    "SELECT * FROM orders WHERE id = ?", (cur.lastrowid,)
                ).fetchone()
            return OrderOut(**dict(order_row))

        with db.stock_lock, db.connect() as conn:
            prod = conn.execute(
                "SELECT * FROM products WHERE id = ?", (body.product_id,)
            ).fetchone()
            if prod is None:
                raise HTTPException(status_code=404, detail="Product not found")
            if prod["stock"] < body.quantity:
                raise HTTPException(status_code=409, detail="Insufficient stock")
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (body.quantity, body.product_id),
            )
            total = (
                int((prod["price_cents"] / 100.0) * body.quantity * 100)
                if "D19" in cfg.defects
                else prod["price_cents"] * body.quantity
            )
            if "D23" in cfg.defects and total % 2 == 1:
                total -= 1
            cur = conn.execute(
                "INSERT INTO orders (user_id, product_id, quantity, total_cents, status, created_at) "
                "VALUES (?, ?, ?, ?, 'confirmed', ?)",
                (user["id"], body.product_id, body.quantity, total, now),
            )
            order_row = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
        return OrderOut(**dict(order_row))

    @app.get("/orders", response_model=list[OrderOut])
    def list_orders(
        page: int = Query(default=1, ge=1),
        limit: int = Query(default=20, ge=1, le=100),
        status_filter: str | None = Query(default=None, alias="status"),
        user: dict[str, Any] = Depends(get_current_user),
    ) -> list[OrderOut]:
        offset = (page - 1) * limit
        if "D02" in cfg.defects:
            offset = (page - 1) * limit + 1

        query = "SELECT * FROM orders WHERE user_id = ?"
        params: list[Any] = [user["id"]]
        if status_filter is not None:
            cleaned_status = status_filter.strip().lower()
            if "D18" in cfg.defects:
                if cleaned_status in {"confirmed", "cancelled"}:
                    query += " AND LOWER(status) = LOWER(?)"
                    params.append(cleaned_status)
                # D18: invalid status silently ignored -> returns everything
            else:
                if cleaned_status not in {"confirmed", "cancelled"}:
                    raise HTTPException(
                        status_code=422,
                        detail="Invalid status filter; expected 'confirmed' or 'cancelled'",
                    )
                if "D10" in cfg.defects:
                    query += " AND status = ?"
                    params.append(status_filter)
                else:
                    query += " AND LOWER(status) = LOWER(?)"
                    params.append(cleaned_status)

        query += " ORDER BY id ASC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with db.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [OrderOut(**dict(r)) for r in rows]

    @app.get("/orders/{order_id}", response_model=OrderOut)
    def get_order(order_id: int, user: dict[str, Any] = Depends(get_current_user)) -> OrderOut:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if "D04" not in cfg.defects and row["user_id"] != user["id"] and user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Not authorized to access this order")
        return OrderOut(**dict(row))

    @app.post("/orders/{order_id}/cancel", response_model=OrderOut)
    def cancel_order(order_id: int, user: dict[str, Any] = Depends(get_current_user)) -> OrderOut:
        with db.stock_lock, db.connect() as conn:
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Order not found")
            if row["user_id"] != user["id"] and user["role"] != "admin":
                raise HTTPException(status_code=403, detail="Not authorized to cancel this order")
            if row["status"] == "cancelled":
                if "D21" in cfg.defects:
                    conn.execute(
                        "UPDATE products SET stock = stock + ? WHERE id = ?",
                        (row["quantity"], row["product_id"]),
                    )
                return OrderOut(**dict(row))
            conn.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
            if "D17" not in cfg.defects:
                conn.execute(
                    "UPDATE products SET stock = stock + ? WHERE id = ?",
                    (row["quantity"], row["product_id"]),
                )
            updated = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return OrderOut(**dict(updated))

    return app


app = create_sut_app()
