# Defect-Detection Matrix

Automated execution of the `apiqa` pytest suite against the **CLEAN** demo SUT and each individually enabled seeded defect (`D01`–`D12`).

| Target | Detected / Status | Failing Tests Count | Sample Failing Test(s) |
|---|---|---:|---|
| `CLEAN` | PASS (100% green) | 0 | — |
| `D01` | Yes | 9 | `tests.test_auth_and_security::test_authorization_role_matrix[admin_create_product_201]`, `tests.test_blind_defects_followup::test_pagination_ordering_stable_no_repeats_or_vanishing`, `tests.test_blind_defects_followup::test_email_uniqueness_is_case_insensitive` |
| `D02` | Yes | 11 | `tests.test_blind_defects_followup::test_pagination_ordering_stable_no_repeats_or_vanishing`, `tests.test_functional_and_concurrency::test_pagination_exact_slices`, `tests.test_functional_and_concurrency::test_filtering_case_insensitive_and_sort_order` |
| `D03` | Yes | 15 | `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[missing_token-delete_product]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[malformed_token-delete_product]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-delete_product]` |
| `D04` | Yes | 2 | `tests.test_auth_and_security::test_bola_prevents_reading_or_cancelling_another_users_order`, `tests.test_systematic_negative_matrix::test_systematic_auth_negative_matrix[get_orders_order_id-auth-other_user_token]` |
| `D05` | Yes | 4 | `tests.test_systematic_negative_matrix::test_systematic_field_negative_matrix[post_orders-quantity-out_of_range]`, `tests.test_validation_and_contract::test_input_validation_boundaries_and_types[order_zero_quantity]`, `tests.test_validation_and_contract::test_input_validation_boundaries_and_types[order_neg_quantity]` |
| `D06` | Yes | 18 | `tests.test_auth_and_security::test_bola_prevents_reading_or_cancelling_another_users_order`, `tests.test_blind_defects_followup::test_order_total_exact_integer_cents_no_float_drift`, `tests.test_functional_and_concurrency::test_health_and_create_status_codes_are_201` |
| `D07` | Yes | 2 | `tests.test_auth_and_security::test_mass_assignment_role_rejected_at_registration[admin]`, `tests.test_auth_and_security::test_mass_assignment_role_rejected_at_registration[superuser]` |
| `D08` | Yes | 1 | `tests.test_auth_and_security::test_excessive_data_exposure_never_returns_password_hash` |
| `D09` | Yes | 17 | `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-auth_me]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-create_product]`, `tests.test_auth_and_security::test_protected_endpoints_reject_invalid_tokens[expired_token-update_product]` |
| `D10` | Yes | 2 | `tests.test_functional_and_concurrency::test_pagination_exact_slices`, `tests.test_functional_and_concurrency::test_filtering_case_insensitive_and_sort_order` |
| `D11` | Yes | 1 | `tests.test_auth_and_security::test_error_response_never_leaks_stack_trace` |
| `D12` | Yes | 1 | `tests.test_auth_and_security::test_login_rate_limit_triggers_429` |
| `D13` | Yes | 3 | `tests.test_blind_defects_followup::test_patch_product_enforces_validation[negative_price]`, `tests.test_blind_defects_followup::test_patch_product_enforces_validation[negative_stock]`, `tests.test_blind_defects_followup::test_patch_product_enforces_validation[extra_field]` |
| `D14` | Yes | 4 | `tests.test_blind_defects_followup::test_pagination_ordering_stable_no_repeats_or_vanishing`, `tests.test_functional_and_concurrency::test_pagination_exact_slices`, `tests.test_functional_and_concurrency::test_filtering_case_insensitive_and_sort_order` |
| `D15` | Yes | 1 | `tests.test_blind_defects_followup::test_email_uniqueness_is_case_insensitive` |
| `D16` | Yes | 1 | `tests.test_blind_defects_followup::test_token_invalidated_after_password_change` |
| `D17` | Yes | 3 | `tests.test_functional_and_concurrency::test_cancel_order_idempotent_and_unsafe_methods`, `tests.test_invariants_and_stateful::test_stateful_orders_machine`, `tests.test_invariants_and_stateful::test_invariant_stock_conservation_repeated_cancel` |
| `D18` | Yes | 1 | `tests.test_blind_defects_followup::test_orders_invalid_status_filter_rejected` |
| `D19` | Yes | 3 | `tests.test_blind_defects_followup::test_order_total_exact_integer_cents_no_float_drift`, `tests.test_invariants_and_stateful::test_stateful_orders_machine`, `tests.test_invariants_and_stateful::test_invariant_order_total_decimal_rounding` |
| `D20` | Yes | 2 | `tests.test_blind_defects_followup::test_method_override_header_cannot_bypass_admin_authz`, `tests.test_invariants_and_stateful::test_invariant_method_override_never_bypasses_authz[x_http_method_override]` |
| `D21` | Yes | 3 | `tests.test_functional_and_concurrency::test_cancel_order_idempotent_and_unsafe_methods`, `tests.test_invariants_and_stateful::test_stateful_orders_machine`, `tests.test_invariants_and_stateful::test_invariant_stock_conservation_repeated_cancel` |
| `D22` | Yes | 1 | `tests.test_invariants_and_stateful::test_invariant_pagination_union_and_price_filter_boundaries` |
| `D23` | Yes | 3 | `tests.test_blind_defects_followup::test_order_total_exact_integer_cents_no_float_drift`, `tests.test_invariants_and_stateful::test_stateful_orders_machine`, `tests.test_invariants_and_stateful::test_invariant_order_total_decimal_rounding` |
| `D24` | Yes | 1 | `tests.test_invariants_and_stateful::test_invariant_user_isolation_and_timestamps` |

## Blind Round 3 & Stability Verification

- **Frozen `tests/` commit**: `a4b0af1fe20d85df9810378dab96ad792afcf6ad`
- **New test file SHA-256 (`tests/test_invariants_and_stateful.py`)**: `5F2C038F40D1454CDD3867FEFD112338F4E5D122E85D9BA22B3A705F7C449F1C`
- **Blind Round 3 (`D21`–`D24`, unchanged frozen suite)**: **`4 / 4` detected** (`D21`: 3 failures, `D22`: 1 failure, `D23`: 3 failures, `D24`: 1 failure; `CLEAN`: 0 failures).
  - Comparison: Round 1 (`1 / 4`, 25%) -> Round 2 (`1 / 4`, 25%) -> Round 3 (`4 / 4`, 100%).
  - **Honest assessment**: Invariant and stateful Hypothesis testing directly targets semantic/business-logic invariants (stock conservation, inclusive bounds, Decimal rounding, user-field isolation) that OpenAPI schema tests miss; however, defects and invariants share a single author.
- **Stateful Test Runtime**: `test_stateful_orders_machine` (`derandomize=True`, `max_examples=12`, `stateful_step_count=10`) ran in **`8.05 s`** (`11.78 s` total for `tests/test_invariants_and_stateful.py`).
- **3x Full Matrix (`CLEAN` + `D01`–`D24`)**: Executed `python -m apiqa.matrix` 3 times in fresh processes; all 3 runs detected `24 / 24` defects with identical `(target, detected, failed_count)` tuples (`RUN2_TIME_CHECK_IDENTICAL: True`).
