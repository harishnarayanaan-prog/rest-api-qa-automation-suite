# Defect Catalog (`D01`–`D20`)

Each defect is toggled independently via `SUT_DEFECTS=Dxx` (comma-separated). **Disclaimer:** `sut` is a synthetic demo API created strictly for QA verification.

> **Self-Check Limitation:** Both the seeded defects (`D01`–`D20`) and the `apiqa` test suite have the same author, so the detection matrix is a self-check rather than independent validation.

| ID | Description | Expected Symptom | OWASP / QA Category |
|---|---|---|---|
| `D01` | Wrong status code on create | `POST /products` or `/orders` returns `200` instead of `201` | API Contract / HTTP Semantics |
| `D02` | Pagination off-by-one | `GET /products` / `GET /orders` uses `(page - 1) * limit + 1` offset, skipping items | Functional / Boundary Logic |
| `D03` | Missing auth check on `DELETE` | `DELETE /products/{id}` skips admin/token check and deletes unauthenticated | OWASP API5:2023 Broken Function Level Authorization |
| `D04` | Broken Object Level Authorization (BOLA) | `GET /orders/{id}` or `/cancel` omits owner check, letting user A read/cancel user B's order | OWASP API1:2023 Broken Object Level Authorization |
| `D05` | Negative/zero order quantity accepted | `POST /orders` skips `quantity >= 1` validation | Input Validation / Business Logic |
| `D06` | Non-atomic stock decrement (race) | Concurrent `POST /orders` reads stock before decrementing without lock, overselling stock | Concurrency / Race Condition |
| `D07` | Mass assignment at registration | `POST /auth/register` honours `"role": "admin"` in request body | OWASP API3:2023 Broken Object Property Level Authorization |
| `D08` | Excessive data exposure | `POST /auth/register` or `GET /auth/me` includes `password_hash` in JSON response | OWASP API3:2023 Excessive Data Exposure |
| `D09` | Expired JWT accepted | Token decoder sets `verify_exp=False`, accepting expired tokens | OWASP API2:2023 Broken Authentication |
| `D10` | Filter & sort defect | `GET /products` uses case-sensitive search and descending sort instead of ascending | Functional / Query Logic |
| `D11` | Stack trace leaked in error response | Internal error handler returns raw `traceback.format_exc()` in 500 JSON response | Security Misconfiguration / Information Disclosure |
| `D12` | No rate limit on login | `POST /auth/login` bypasses per-email rate limiter, never returning `429` | OWASP API4:2023 Unrestricted Resource Consumption |
| `D13` | `PATCH` skips validation | `PATCH /products/{id}` applies raw JSON without Pydantic bounds/extra-field validation | Input Validation / API8:2023 |
| `D14` | Unstable pagination ordering | `GET /products` orders non-deterministically across pages so items repeat or vanish | Functional / Pagination Determinism |
| `D15` | Case-sensitive email uniqueness | `POST /auth/register` treats `Alice@Example.com` and `alice@example.com` as distinct accounts | Auth / Business Logic |
| `D16` | Token valid after password change | `POST /auth/change-password` does not invalidate previously issued JWTs | OWASP API2:2023 Session Invalidation |
| `D17` | Cancel does not restock | `POST /orders/{id}/cancel` marks order cancelled without returning quantity to product stock | Business Logic / Inventory |
| `D18` | Invalid status filter silently ignored | `GET /orders?status=invalid` returns all orders (`200`) instead of `422` | Input Validation / Query Logic |
| `D19` | Float rounding error in order total | `POST /orders` converts `price_cents` to float dollars, losing 1 cent on e.g. `1999 * 3` (`5996` vs `5997`) | Business Logic / Arithmetic |
| `D20` | `X-HTTP-Method-Override` authz bypass | `DELETE /products/{id}` skips `require_admin` when `X-HTTP-Method-Override` header is present | OWASP API5:2023 Broken Function Level Authorization |
| `D21` | Repeated cancel restocks again | `POST /orders/{id}/cancel` increments product stock even when order status is already `cancelled` | Business-logic state-transition / stock conservation |
| `D22` | Exclusive upper price filter | `GET /products?max_price_cents=...` uses `<` instead of `<=`, excluding boundary items | Off-by-one filter predicate |
| `D23` | Order total half-down rounding | `POST /orders` subtracts 1 cent on odd cent totals (simulating half-down vs `ROUND_HALF_UP`) | Financial arithmetic / rounding drift |
| `D24` | User list exposes emails | `GET /users` includes `email` for all users even when caller is not `admin` | OWASP API3:2023 Excessive Data Exposure |
