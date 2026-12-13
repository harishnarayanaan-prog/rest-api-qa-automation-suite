# REST API QA Automation Suite (`apiqa` + Demo `sut`)

A self-contained REST API QA automation portfolio project featuring:
1. **`sut`** — a small FastAPI + SQLite demo "Orders" API (the System Under Test) with **12 switchable seeded defects** (`SUT_DEFECTS=D01,D02,...`) for mutation/defect-detection verification. *The SUT is a demo written specifically for testing and is not a real-world production system.*
2. **`apiqa`** — a typed `httpx` + `pytest` + `jsonschema` automation framework and 109-test suite (plus 1 opt-in live-server smoke test) that validates security, contracts, concurrency, pagination, and input boundaries.

## Headline Result: 12 / 12 Seeded Defects Caught

Running `python -m apiqa.matrix` executes the full non-live suite (`109` tests) against the **CLEAN** SUT (`109 passed`, `0 failed`) and once per seeded defect (`D01`–`D12`). All 12 defects are detected (`12/12`). See [docs/defect_detection_matrix.md](docs/defect_detection_matrix.md) for the exact failing tests per defect.

- **SUT line coverage achieved by suite:** `86%` (`351` statements, `50` missed — demo SUT, not a real-world application).
- **Live HTTP smoke (`tests/test_live_smoke.py`):** `1 passed` against a real `uvicorn` process (`Live-smoke verified`).
- **Lint (`ruff check src tests`):** `All checks passed!`

## Setup & Commands

```powershell
# 1. Create and activate local virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install pinned dependencies (or from pyproject.toml)
pip install -e .

# 3. Run the automated test suite (in-process TestClient, offline)
$env:PYTHONPATH = "src"
pytest -m "not live" --cov=sut --cov-report=term-missing -q

# 4. Run the defect-detection matrix (CLEAN + D01..D12)
python -m apiqa.matrix

# 5. Run the live uvicorn smoke test (outside sandbox / real local socket)
uvicorn sut.app:app --host 127.0.0.1 --port 8000
# In another shell:
$env:APIQA_LIVE_URL = "http://127.0.0.1:8000"
pytest -m live -v

# 6. Lint
ruff check src tests
```

## How to Read the Defect-Detection Matrix

- `CLEAN` must pass 100% (`0` failing tests).
- Each row `D01`–`D12` enables exactly one defect via `SUT_DEFECTS=Dxx` in an isolated temporary SQLite database and runs the same 109-test suite.
- `Detected = Yes` means at least one test failed for the right reason when that defect was injected.

## Safety Guards

- `apiqa` refuses non-local base URLs (`http(s)://` not targeting `127.0.0.1`, `localhost`, or `::1`) unless `ALLOW_REMOTE=1` is explicitly set.
- `sut` binds to `127.0.0.1` by default (`SUTConfig.host = "127.0.0.1"`).
- `ApiClient` redacts `Authorization` headers and token fields in failure diagnostics and never logs raw secrets.

## Documentation & Limitations

- [docs/architecture.md](docs/architecture.md) — SUT + `apiqa` architecture and request flow
- [docs/test_strategy.md](docs/test_strategy.md) — risk-based strategy, test pyramid, and scope boundaries
- [docs/defect_catalog.md](docs/defect_catalog.md) — catalog of `D01`–`D12` with OWASP/QA categories
- [docs/defect_detection_matrix.md](docs/defect_detection_matrix.md) — measured detection results
- [docs/verification_matrix.md](docs/verification_matrix.md) — feature-to-test verification table
- [docs/ci/ci.yml](docs/ci/ci.yml) — GitHub Actions workflow template (`Not verified`: current `gh` CLI token lacks `workflow` scope)
- **Pending (COULD tier):** Schemathesis fuzzing, Docker packaging, mutation testing (`mutmut`), Allure reporting.
