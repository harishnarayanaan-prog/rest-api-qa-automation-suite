# Defect-Detection Matrix

Automated execution of the `apiqa` pytest suite against the **CLEAN** demo SUT and each individually enabled seeded defect (`D01`–`D12`).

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
