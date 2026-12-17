# Verification Matrix

Status labels follow strict evidence rules: `Unit-test verified` | `Integration-test verified` | `Live-smoke verified` | `Lint verified` | `Not verified`.

| Feature / Area | Verification Evidence | Status |
|---|---|---|
| Demo SUT (`sut`) CRUD, auth, orders, stock locking | `tests/test_functional_and_concurrency.py`, `tests/test_validation_and_contract.py`, `tests/test_mutation_survivors.py` (269 offline tests, 85% coverage on `sut/`) | Integration-test verified |
| Auth & Security (JWT, `alg=none`, BOLA, mass assignment, rate limit, no secret logging) | `tests/test_auth_and_security.py` | Integration-test verified |
| Framework SSRF / local-only URL guard (`ALLOW_REMOTE`) | `tests/test_auth_and_security.py::test_framework_refuses_non_local_urls_unless_allowed` | Unit-test verified |
| OpenAPI 3.x contract validation (`apiqa.contract`) | `tests/test_validation_and_contract.py::test_openapi_schema_compliance_across_endpoints` | Integration-test verified |
| Seeded defect detection (`D01`–`D24` + `CLEAN`) | `python -m apiqa.matrix` (`docs/defect_detection_matrix.md`: 24/24 detected, CLEAN 100% green) | Integration-test verified |
| Independent AST mutation testing (`apiqa.mutate`) | `src/apiqa/mutate.py` (`docs/mutation_summary.json`: DEV before `80.00%`, DEV after `97.30%`, HELD-OUT `68.75%`) | Integration-test verified |
| Invariant & stateful Hypothesis tests | `tests/test_invariants_and_stateful.py` (9 tests, `derandomize=True`) | Integration-test verified |
| Live HTTP `uvicorn` server smoke | `tests/test_live_smoke.py` against `uvicorn sut.app:app --host 127.0.0.1 --port 8000` (`1 passed`) | Live-smoke verified |
| Static linting (`ruff`) | `ruff check src tests` (`All checks passed!`) | Lint verified |
| GitHub Actions CI (`docs/ci/ci.yml`) | Template saved at `docs/ci/ci.yml`; not pushed to `.github/workflows/` because current `gh` token lacks `workflow` scope | Not verified |
