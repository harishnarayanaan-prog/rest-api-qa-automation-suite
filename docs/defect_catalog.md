# Defect Catalog (`D01`–`D12`)

Each defect is toggled independently via `SUT_DEFECTS=Dxx` (comma-separated). **Disclaimer:** `sut` is a synthetic demo API created strictly for QA verification.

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
