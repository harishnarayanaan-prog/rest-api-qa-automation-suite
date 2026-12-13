# Test Strategy

## Risk-Based Approach & Test Pyramid

1. **Contract & Schema Layer (`@pytest.mark.contract`)**: Validates response payloads from `/auth/register`, `/auth/login`, `/products`, and `/orders` against the live `/openapi.json` schema via `jsonschema.Draft202012Validator`.
2. **Security & Authorization Layer (`@pytest.mark.security`)**: Tests authentication failure modes (missing, malformed, expired, tampered, `alg=none`), role-based authorization matrix (`user` vs `admin`), BOLA, mass assignment, password-hash non-exposure, stack-trace suppression, login rate limiting, CORS headers, and framework safety guards (`ALLOW_REMOTE`, token redaction).
3. **Input Validation & Negative Layer (`@pytest.mark.negative`)**: Parametrized boundary tests (empty bodies, missing/extra fields, wrong types, wrong `Content-Type`, negative/zero quantities, invalid pagination `page`/`limit`, `404` unknown resources, `405` unsafe/unsupported methods).
4. **Functional & Concurrency Layer (`@pytest.mark.regression`, `@pytest.mark.slow`)**: Pagination exact slices, case-insensitive filtering & ordering, idempotent/repeated cancel rules, multi-threaded concurrent order creation verifying zero stock overselling, and informational latency reporting (`p50`/`p95` without brittle timing assertions).
5. **Live Process Smoke (`@pytest.mark.live`)**: Opt-in real-socket HTTP verification against `uvicorn sut.app:app`.

## What Is NOT Covered

- Horizontal/multi-worker distributed locking (SQLite single-process demo).
- Property-based OpenAPI fuzzing (Schemathesis listed as Pending).
- Real external payment/email integrations (none exist in the demo SUT).
- Performance/load benchmarking under sustained high RPS.
