# Architecture

`RestApiQASuite` separates the **System Under Test (`src/sut`)** from the **QA Automation Framework (`src/apiqa`)** and **Test Suite (`tests/`)**.

```mermaid
flowchart LR
    Tests["pytest Suite (tests/)\n109 offline + 1 live"] --> Client["apiqa.client.ApiClient\n(redacted logs, local-only guard)"]
    Tests --> Builders["apiqa.builders.DataBuilder\n(seeded synthetic payloads)"]
    Tests --> Contract["apiqa.contract\n(OpenAPI Draft202012)"]
    Matrix["apiqa.matrix\n(CLEAN + D01..D12 runner)"] --> Tests
    Client -->|TestClient or Live HTTP| SUT["sut.app (FastAPI)\nSUT_DEFECTS switch"]
    SUT --> Security["sut.security\n(PyJWT + scrypt)"]
    SUT --> DB["sut.db (SQLite)\nisolated per-test tmp_path"]
```

## Module Responsibilities

- `src/sut/config.py`: `SUTConfig`, `127.0.0.1` default host, `SUT_DEFECTS` parser (`has_defect("Dxx")`).
- `src/sut/db.py`: SQLite schema initialization (`users`, `products`, `orders`) and connection helper.
- `src/sut/security.py`: `scrypt` password hashing/verification and JWT creation/decoding.
- `src/sut/schemas.py`: Strict Pydantic v2 request/response models (`extra="forbid"`).
- `src/sut/app.py`: FastAPI routes (`/health`, `/auth/register`, `/auth/login`, `/auth/me`, `/products`, `/orders`) and defect injection branches `D01`–`D12`.
- `src/apiqa/config.py`: `ApiQAConfig` with `validate_base_url` SSRF/target-safety guard.
- `src/apiqa/client.py`: Typed `httpx` wrapper with `format_failure` secret redaction.
- `src/apiqa/builders.py`: Deterministic seeded test data generator (`example.com` emails, safe synthetic products).
- `src/apiqa/contract.py`: OpenAPI `$ref` resolution and `jsonschema.Draft202012Validator` validation.
- `src/apiqa/matrix.py`: Automated `CLEAN` + `D01`–`D12` runner outputting `docs/defect_detection_matrix.md` and `reports/defect_detection_matrix.json`.
