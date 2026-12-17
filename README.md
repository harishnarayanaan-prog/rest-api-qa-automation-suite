# REST API QA Automation Suite (`apiqa` + Demo `sut`)

A self-contained REST API QA automation portfolio project featuring:
1. **`sut`** — a small FastAPI + SQLite demo "Orders" API (the System Under Test) with **24 switchable seeded defects** (`SUT_DEFECTS=D01,D02,...`) for defect-detection verification. *The SUT is a demo written specifically for testing and is not a real-world production system.*
2. **`apiqa`** — a typed `httpx` + `pytest` + `jsonschema` + `hypothesis` automation framework and 269-test suite (plus 1 opt-in live-server smoke test) and an independent AST mutation runner (`apiqa.mutate`) that validates security, contracts, concurrency, pagination, invariants, and input boundaries.

## Headline Results: 24 / 24 Seeded Defects & Independent Mutation Testing

Running `python -m apiqa.matrix` executes the non-live suite (`269` tests) against the **CLEAN** SUT (`269 passed`, `0 failed`) and once per seeded defect (`D01`–`D24`). All 24 defects are detected (`24/24`). Because Blind Round 3 (`D21`–`D24`) was not independent (defects and invariants were designed from the same prompt, and defects and tests share one author), `apiqa.mutate` provides an **independent** measure via automatically generated AST mutants (`160` mutants, `80` DEV / `80` HELD-OUT, manifest SHA-256 `30227a809db2325f14318deb964bee914d57a8b52f0b4f6535c794970f7a91d3`):

- **DEV mutation score:** `80.00%` (`64/80`, Wilson `[0.6995, 0.8730]`) before -> `97.30%` (`72/74`, `6` timeouts, Wilson `[0.9067, 0.9926]`) after `tests/test_mutation_survivors.py`.
- **HELD-OUT mutation score (evaluated once):** `68.75%` (`55/80`, `0` timeouts, Wilson `[0.5793, 0.7785]`).
- **SUT line coverage achieved by suite:** `85%` (`421` statements, `65` missed — demo SUT, not a real-world application).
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
- **Pending (COULD tier):** Schemathesis fuzzing, Docker packaging, Allure reporting, GitHub Actions CI (`Not verified`: current `gh` CLI token lacks `workflow` scope).
