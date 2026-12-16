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

- **Single-author limitation**: The demo SUT defects (`D01`–`D24`) and the QA suite share one author; blind-round detection rates measure how well invariant/stateful testing covers semantic defect classes rather than true independent QA discovery.
- Horizontal/multi-worker distributed locking (SQLite single-process demo).
- Property-based OpenAPI fuzzing (Schemathesis listed as Pending).
- Real external payment/email integrations (none exist in the demo SUT).
- Performance/load benchmarking under sustained high RPS.
