# Test Strategy

## Risk-Based Approach & Test Pyramid

1. **Contract & Schema Layer (`@pytest.mark.contract`)**: Validates response payloads from `/auth/register`, `/auth/login`, `/products`, and `/orders` against the live `/openapi.json` schema via `jsonschema.Draft202012Validator`.
2. **Security & Authorization Layer (`@pytest.mark.security`)**: Tests authentication failure modes (missing, malformed, expired, tampered, `alg=none`), role-based authorization matrix (`user` vs `admin`), BOLA, mass assignment, password-hash non-exposure, stack-trace suppression, login rate limiting, CORS headers, and framework safety guards (`ALLOW_REMOTE`, token redaction).
3. **Input Validation & Negative Layer (`@pytest.mark.negative`)**: Parametrized boundary tests plus an **OpenAPI-driven systematic negative matrix** (`src/apiqa/negative_matrix.py` + `tests/test_systematic_negative_matrix.py`). The matrix inspects `create_sut_app().openapi()` at collection time and generates:
   - **Per-operation, per-field cases (`96` cases across body/query/path parameters)**: `missing_required`, `null`, `wrong_type`, `out_of_range`, `over_length`, `extra_unknown_field`, and `empty_string`, with readable IDs (`<op>-<field>-<case>`).
   - **Per-protected-operation auth cases (`36` cases across `10` protected operations)**: `no_token`, `malformed_token`, `expired_token`, `other_user_token` (owner-scoped), and `wrong_role` (admin-only).
   - **Total systematic matrix coverage**: `132` parametrized cases across the SUT's `15` OpenAPI operations (`11` paths).
4. **Functional & Concurrency Layer (`@pytest.mark.regression`, `@pytest.mark.slow`)**: Pagination exact slices, case-insensitive filtering & ordering, idempotent/repeated cancel rules, multi-threaded concurrent order creation verifying zero stock overselling, and informational latency reporting (`p50`/`p95` without brittle timing assertions).
5. **Live Process Smoke (`@pytest.mark.live`)**: Opt-in real-socket HTTP verification against `uvicorn sut.app:app`.

## What Is NOT Covered

- Horizontal/multi-worker distributed locking (SQLite single-process demo).
- Property-based OpenAPI fuzzing (Schemathesis listed as Pending).
- Real external payment/email integrations (none exist in the demo SUT).
- Performance/load benchmarking under sustained high RPS.
