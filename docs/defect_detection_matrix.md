# Defect-Detection Matrix

Automated execution of the `apiqa` pytest suite against the **CLEAN** demo SUT and each individually enabled seeded defect (`D01`–`D20`).

| Target | Detected / Status | Failing Tests Count | Sample Failing Test(s) |
|---|---|---:|---|
| `CLEAN` | PASS (100% green) | 0 | — |
| `D01` | Yes | 3 | `tests.test_auth_and_security::test_authorization_role_matrix[admin_create_product_201]`, `tests.test_functional_and_concurrency::test_health_and_create_status_codes_are_201`, `tests.test_validation_and_contract::test_openapi_schema_compliance_across_endpoints` |
| `D02` | Yes | 7 | `tests.test_functional_and_concurrency::test_pagination_exact_slices`, `tests.test_functional_and_concurrency::test_filtering_case_insensitive_and_sort_order`, `tests.test_functional_and_concurrency::test_cancel_order_idempotent_and_unsafe_methods` |
| `D03` | Yes | 7 | `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[missing_token-delete_product]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[malformed_token-delete_product]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-delete_product]` |
| `D04` | Yes | 1 | `tests.test_auth_and_security::test_bola_prevents_reading_or_cancelling_another_users_order` |
| `D05` | Yes | 3 | `tests.test_validation_and_contract::test_input_validation_boundaries_and_types[order_zero_quantity]`, `tests.test_validation_and_contract::test_input_validation_boundaries_and_types[order_neg_quantity]`, `tests.test_validation_and_contract::test_input_validation_boundaries_and_types[order_large_neg_quantity]` |
| `D06` | Yes | 1 | `tests.test_functional_and_concurrency::test_concurrent_order_creation_never_oversells_stock` |
| `D07` | Yes | 2 | `tests.test_auth_and_security::test_mass_assignment_role_rejected_at_registration[admin]`, `tests.test_auth_and_security::test_mass_assignment_role_rejected_at_registration[superuser]` |
| `D08` | Yes | 1 | `tests.test_auth_and_security::test_excessive_data_exposure_never_returns_password_hash` |
| `D09` | Yes | 8 | `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-auth_me]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-create_product]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-update_product]` |
| `D10` | Yes | 2 | `tests.test_functional_and_concurrency::test_pagination_exact_slices`, `tests.test_functional_and_concurrency::test_filtering_case_insensitive_and_sort_order` |
| `D11` | Yes | 1 | `tests.test_auth_and_security::test_error_response_never_leaks_stack_trace` |
| `D12` | Yes | 1 | `tests.test_auth_and_security::test_login_rate_limit_triggers_429` |
| `D13` | Yes (post-followup) | 3 | `tests.test_blind_defects_followup::test_patch_product_enforces_validation[negative_price]`, `[negative_stock]`, `[extra_field]` |
| `D14` | Yes (blind + post-followup) | 2 | `tests.test_functional_and_concurrency::test_filtering_case_insensitive_and_sort_order`, `tests.test_blind_defects_followup::test_pagination_ordering_stable_no_repeats_or_vanishing` |
| `D15` | Yes (post-followup) | 1 | `tests.test_blind_defects_followup::test_email_uniqueness_is_case_insensitive` |
| `D16` | Yes (post-followup) | 1 | `tests.test_blind_defects_followup::test_token_invalidated_after_password_change` |
| `D17` | Yes (blind round 2) | 1 | `tests.test_functional_and_concurrency::test_cancel_order_idempotent_and_unsafe_methods` |
| `D18` | Yes (post-followup) | 1 | `tests.test_blind_defects_followup::test_orders_invalid_status_filter_rejected` |
| `D19` | Yes (post-followup) | 1 | `tests.test_blind_defects_followup::test_order_total_exact_integer_cents_no_float_drift` |
| `D20` | Yes (post-followup) | 1 | `tests.test_blind_defects_followup::test_method_override_header_cannot_bypass_admin_authz` |

## Stability Verification
- **3x Full Matrix (`D01`–`D12`):** Executed `python -m apiqa.matrix` 3 times in fresh processes; all 3 runs produced **identical** detection outcomes and failure counts (`matrix_3x_identical: True`).
- **`D06` Concurrency Race (`test_concurrent_order_creation_never_oversells_stock`):**
  - `SUT_DEFECTS=D06`: **20 / 20** detected (`100%`).
  - `CLEAN`: **0 / 20** flakes (`0%`).

## Blind Round 1 (`tests/` Frozen at Commit `298b3fc74aeaa95fd34ac481cddeaa3b5a27195b`)
- **Frozen `tests/` SHA-256s:** `conftest.py` (`257300F8...`), `test_auth_and_security.py` (`F61EC9C8...`), `test_functional_and_concurrency.py` (`F4A0CE6F...`), `test_live_smoke.py` (`C839F0A1...`), `test_validation_and_contract.py` (`DB2AD894...`).
- **Blind Round 1 Result (before adding `test_blind_defects_followup.py`):** **1 / 4 detected**
  - `D13` (`PATCH` skips validation): **MISSED** (0 failures; suite had no `PATCH` tests)
  - `D14` (unstable pagination ordering): **DETECTED** (`test_filtering_case_insensitive_and_sort_order`)
  - `D15` (case-sensitive email uniqueness): **MISSED** (0 failures)
  - `D16` (token valid after password change): **MISSED** (0 failures)
- **Post-Followup Result:** After adding `tests/test_blind_defects_followup.py`, `CLEAN` passes (`115 passed, 1 skipped`) and `D13`–`D16` are all detected.

## Blind Round 2 (`tests/` Frozen at Commit `323b1f4538014c59bcb0867e6aabc0d8d8c8e22c`)
- **Systematic Negative Matrix:** `132` OpenAPI-driven cases (`96` per-field + `36` per-auth) added before freezing.
- **Frozen `tests/` SHA-256s:** `conftest.py` (`257300F8...`), `test_auth_and_security.py` (`F61EC9C8...`), `test_blind_defects_followup.py` (`F10F2F05...`), `test_functional_and_concurrency.py` (`F4A0CE6F...`), `test_live_smoke.py` (`C839F0A1...`), `test_systematic_negative_matrix.py` (`70563024...`), `test_validation_and_contract.py` (`DB2AD894...`).
- **Blind Round 2 Result (unchanged frozen suite vs `CLEAN` and `D17`–`D20`):**
  - `CLEAN`: **PASS** (`247 passed, 1 deselected`)
  - **Blind Detection:** **1 / 4 detected**
    - `D17` (cancel does not restock): **DETECTED** (`test_cancel_order_idempotent_and_unsafe_methods`)
    - `D18` (invalid status filter silently ignored): **MISSED** (0 failures)
    - `D19` (float rounding error in order total): **MISSED** (0 failures)
    - `D20` (`X-HTTP-Method-Override` authz bypass): **MISSED** (0 failures)
- **Did the systematic matrix improve blind detection?** **No** (`1/4` in Round 2 vs `1/4` in Round 1). The systematic matrix covers OpenAPI schema/type/range/token invariants, whereas `D18` (semantic enum on an untyped query string), `D19` (arithmetic precision bug for specific `price * qty` pairs), and `D20` (custom header auth bypass) require semantic, arithmetic, and header-smuggling checks.
- **Post-Followup Result:** Added targeted tests for `D18`–`D20` in `tests/test_blind_defects_followup.py`; `CLEAN` passes (`250 passed, 1 deselected`) and `D17`–`D20` are all detected.

## Limitations & CI Status
- **Self-Check Limitation:** Both the seeded defects (`D01`–`D20`) and the `apiqa` test suite have the same author, so the detection matrix is a self-check, not independent validation.
- **CI Status (`Not verified`):** `gh auth status` token scopes are `'gist', 'read:org', 'repo'` (missing `"workflow"` scope), so `docs/ci/ci.yml` was not moved to `.github/workflows/ci.yml`.
