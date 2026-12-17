# Test Strategy

## Risk-Based Approach & Test Pyramid

1. **Contract & Schema Layer (`@pytest.mark.contract`)**: Validates response payloads from `/auth/register`, `/auth/login`, `/products`, and `/orders` against the live `/openapi.json` schema via `jsonschema.Draft202012Validator`.
2. **Security & Authorization Layer (`@pytest.mark.security`)**: Tests authentication failure modes (missing, malformed, expired, tampered, `alg=none`), role-based authorization matrix (`user` vs `admin`), BOLA, mass assignment, password-hash non-exposure, stack-trace suppression, login rate limiting, CORS headers, and framework safety guards (`ALLOW_REMOTE`, token redaction).
3. **Input Validation & Negative Layer (`@pytest.mark.negative`)**: Parametrized boundary tests plus an **OpenAPI-driven systematic negative matrix** (`src/apiqa/negative_matrix.py` + `tests/test_systematic_negative_matrix.py`). The matrix inspects `create_sut_app().openapi()` at collection time and generates:
   - **Per-operation, per-field cases (`96` cases across body/query/path parameters)**: `missing_required`, `null`, `wrong_type`, `out_of_range`, `over_length`, `extra_unknown_field`, and `empty_string`, with readable IDs (`<op>-<field>-<case>`).
   - **Per-protected-operation auth cases (`36` cases across `10` protected operations)**: `no_token`, `malformed_token`, `expired_token`, `other_user_token` (owner-scoped), and `wrong_role` (admin-only).
   - **Total systematic matrix coverage**: `132` parametrized cases across the SUT's `15` OpenAPI operations (`11` paths).
4. **Functional & Concurrency Layer (`@pytest.mark.regression`, `@pytest.mark.slow`)**: Pagination exact slices, case-insensitive filtering & ordering, idempotent/repeated cancel rules, multi-threaded concurrent order creation verifying zero stock overselling, and informational latency reporting (`p50`/`p95` without brittle timing assertions).
5. **Invariant & Stateful Layer (`tests/test_invariants_and_stateful.py`, Hypothesis `RuleBasedStateMachine`)**: Deterministic (`derandomize=True`, fixed seed) stateful sequences and semantic invariants verifying:
   - Order total equals `Decimal` `ROUND_HALF_UP` of unit price × quantity.
   - Stock conservation across `create_order`, `cancel_order`, and repeated cancels.
   - Pagination completeness (union of pages = full set, no duplicates, stable order).
   - Filter predicate & inclusive boundary guarantees, plus 422 on invalid enums.
   - Object/field isolation (`GET /users` never exposes other users' `email` to non-admins).
   - Authorization invariance under `X-HTTP-Method-Override`, `X-Method-Override`, and `X-HTTP-Method`.
   - Idempotency of safe `GET` methods and timezone-aware ISO timestamps.
6. **Live Process Smoke (`@pytest.mark.live`)**: Opt-in real-socket HTTP verification against `uvicorn sut.app:app`.

## What Schema Tests Can vs. Cannot Catch

- **Schema & negative matrix tests catch** structural contract drift, missing required fields, wrong types, out-of-range bounds, and missing auth on endpoints.
- **Schema tests cannot catch** semantic/business-logic defects that return valid JSON schemas (e.g., double-restocking on repeated cancel, exclusive vs. inclusive filter bounds, subtle rounding drift, or leaking an optional field like `email` in a dict response). Invariant and stateful tests directly target these state transitions and cross-request properties.

## Limitations

- **Single-author limitation**: The demo SUT defects (`D01`–`D24`) and the QA suite share one author; blind-round detection rates (including Blind Round 3, which was not independent because defects and invariants shared the same prompt) measure how well invariant/stateful testing covers semantic defect classes rather than true independent discovery.
- **Independent Mutation Testing (`src/apiqa/mutate.py`)**:
  - AST mutation runner mutates temporary copies of `src/sut/{app.py, security.py, db.py}` (excluding docstrings, logging, and `cfg.defects` branches).
  - **Fast Subset Command**: `python -m pytest -m "not live and not slow" -x -q --tb=no` (90s per-mutant timeout).
  - **Sampled Mutants (`seed=42`, `160` total = `80` DEV / `80` HELD-OUT)**:
    - **Locked Manifest SHA-256**: `30227a809db2325f14318deb964bee914d57a8b52f0b4f6535c794970f7a91d3`
- Horizontal/multi-worker distributed locking (SQLite single-process demo).
- Property-based OpenAPI fuzzing (Schemathesis listed as Pending).
- Real external payment/email integrations (none exist in the demo SUT).
- Performance/load benchmarking under sustained high RPS.

## Independent Mutation Testing (`src/apiqa/mutate.py`)

Because Blind Round 3 (`D21`–`D24`) shared defect themes and invariants in the same prompt, it was **not** an independent measure of suite strength. To obtain an independent measure where changes are generated automatically without test author bias, we built a Windows-compatible AST mutation runner (`src/apiqa/mutate.py`; `mutmut` requires `os.fork` and cannot run on Windows) targeting `src/sut/{app.py, security.py, db.py}` business logic (excluding docstrings and logging lines), mutating only temporary copies of `src/sut/`.

- **Fast-subset command**: `python -m pytest -o pythonpath= -m "not live and not slow" -x -q --tb=no` (per-mutant timeout `120s`; `-o pythonpath=` ensures `PYTHONPATH=<tmp_src>;src` loads the mutated SUT).
- **Pre-registered manifest**: `160` mutants sampled deterministically (`seed=42`), split `80` DEV / `80` HELD-OUT, manifest SHA-256 `30227a809db2325f14318deb964bee914d57a8b52f0b4f6535c794970f7a91d3`.
- **Summary artifact**: `docs/mutation_summary.json`.

### Mutation Scores (Wilson 95% CIs; timeouts reported separately)

| Split | Killed | Survived | Timeout | Score `killed / (killed + survived)` | Wilson 95% CI |
|---|---:|---:|---:|---:|---|
| DEV (before) | 64 | 16 | 0 | 80.00% (`0.8000`) | `[0.6995, 0.8730]` |
| DEV (after `tests/test_mutation_survivors.py`) | 72 | 2 | 6 | 97.30% (`0.9730`) | `[0.9067, 0.9926]` |
| HELD-OUT (evaluated ONCE after new tests) | 55 | 25 | 0 | 68.75% (`0.6875`) | `[0.5793, 0.7785]` |

### DEV Survivor Classification (16 survivors in DEV before)

- **Equivalent (7)**:
  - `e7bc5dd461ba` (`app.py:122`, `And -> Or`), `332e016edb4b` (`app.py:122`, `In -> NotIn`): inside `"D07" in cfg.defects` branch; line 118 already rejects `extra` when `D07` is inactive on clean SUT.
  - `5c0f4c236db5`, `b9ff74f0d096` (`app.py:417`, `Mult -> FloorDiv`), `5c72c36fc86e` (`app.py:417`, `100 -> 101`): inside `"D19" in cfg.defects` dead branch on clean SUT.
  - `c8fcec00aed1` (`db.py:21`, `False -> True`): `check_same_thread` in per-context `sqlite3.connect` behaves identically on same-thread requests.
  - `3b738218a06a` (`app.py:88`, `0 -> 1`): `payload.get("ver", 0)` fallback when `create_token` always sets `"ver"`.
- **Missing test (7)** — killed by `tests/test_mutation_survivors.py`:
  - `ad1907ffb884` (`app.py:60`, `allow_credentials=True -> False`): added CORS preflight `Access-Control-Allow-Credentials: true` check.
  - `b29c01ad1967` (`app.py:228`, `limit default 20 -> 21`): added `/products` default limit=20 check with 22 products.
  - `d3da2491c70e` (`app.py:436`, `limit default 20 -> 21`): added `/orders` default limit=20 check with 22 orders.
  - `371107b2d535` (`app.py:230`, `min_price_cents ge=0 -> 1`): added `min_price_cents=0` accepted (200) check.
  - `7360e3991989` (`app.py:231`, `max_price_cents ge=0 -> 1`): added `max_price_cents=0` accepted (200) check.
  - `c0dafb1cbcad` (`app.py:410`, `stock < quantity -> <=`): added exact-stock purchase boundary check (`quantity == stock`).
  - `a5721b2cdcb4` (`security.py:75`, `max_attempts=5 -> 6`): added `LoginRateLimiter()` default boundary test (5 allowed, 6th blocked).
- **Weak assertion (2)** — killed by `tests/test_mutation_survivors.py`:
  - `3f9b192dd811` (`app.py:163`, `401 -> 402` on bad login): asserted exact `401`.
  - `03c1e7b2d1e1` (`app.py:411`, `409 -> 410` on insufficient stock): asserted exact `409`.

**Limitation**: Defects (`D01`–`D24`) and tests share one author; automatically generated AST mutants do not, which is why the unseen HELD-OUT split (`68.75%`) is substantially lower than DEV-after (`97.30%`).
