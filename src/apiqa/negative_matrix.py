"""Systematic per-operation, per-field, and per-auth negative matrix generator from openapi.json."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FieldNegativeCase:
    """Single generated negative input case for an OpenAPI operation."""

    case_id: str
    method: str
    path: str
    location: str  # "body" | "query" | "path"
    field_name: str
    case_kind: str
    payload: dict[str, Any] | None
    query_params: dict[str, Any] | None
    path_override: str | None
    needs_auth: str  # "none" | "user" | "admin"
    expected_statuses: tuple[int, ...]


@dataclass(frozen=True)
class AuthNegativeCase:
    """Single generated auth/authz negative case for a protected OpenAPI operation."""

    case_id: str
    method: str
    path: str
    auth_case: str  # no_token | malformed_token | expired_token | other_user_token | wrong_role
    payload: dict[str, Any] | None
    expected_statuses: tuple[int, ...]


_VALID_BODY_DEFAULTS: dict[str, dict[str, Any]] = {
    "RegisterRequest": {
        "email": "negmatrix@example.com",
        "username": "neguser",
        "password": "Password123!",
    },
    "LoginRequest": {"email": "user@example.com", "password": "Password123!"},
    "PasswordChangeRequest": {
        "current_password": "Password123!",
        "new_password": "NewPassword123!",
    },
    "ProductCreate": {
        "name": "Matrix Widget",
        "category": "widgets",
        "price_cents": 1500,
        "stock": 20,
    },
    "ProductUpdate": {"name": "Updated Widget", "price_cents": 1800, "stock": 15},
    "OrderCreate": {"product_id": 1, "quantity": 1},
}

_PROTECTED_OPS: dict[tuple[str, str], dict[str, Any]] = {
    ("post", "/auth/change-password"): {"role": "user", "owner_check": False, "schema": "PasswordChangeRequest"},
    ("get", "/auth/me"): {"role": "user", "owner_check": False, "schema": None},
    ("post", "/products"): {"role": "admin", "owner_check": False, "schema": "ProductCreate"},
    ("put", "/products/{product_id}"): {"role": "admin", "owner_check": False, "schema": "ProductCreate"},
    ("patch", "/products/{product_id}"): {"role": "admin", "owner_check": False, "schema": "ProductUpdate"},
    ("delete", "/products/{product_id}"): {"role": "admin", "owner_check": False, "schema": None},
    ("post", "/orders"): {"role": "user", "owner_check": False, "schema": "OrderCreate"},
    ("get", "/orders"): {"role": "user", "owner_check": False, "schema": None},
    ("get", "/orders/{order_id}"): {"role": "user", "owner_check": True, "schema": None},
    ("post", "/orders/{order_id}/cancel"): {"role": "user", "owner_check": True, "schema": None},
}


def _resolve_schema(openapi: dict[str, Any], ref_or_schema: dict[str, Any]) -> dict[str, Any]:
    if "$ref" in ref_or_schema:
        name = ref_or_schema["$ref"].split("/")[-1]
        return openapi["components"]["schemas"][name]
    return ref_or_schema


def _op_slug(method: str, path: str) -> str:
    clean = path.strip("/").replace("/", "_").replace("{", "").replace("}", "").replace("-", "_")
    return f"{method.lower()}_{clean or 'root'}"


def _extract_int_min(prop: dict[str, Any]) -> int:
    if "minimum" in prop:
        return int(prop["minimum"])
    for opt in prop.get("anyOf", []):
        if "minimum" in opt:
            return int(opt["minimum"])
    return 1


def _extract_str_max(prop: dict[str, Any]) -> int:
    if "maxLength" in prop:
        return int(prop["maxLength"])
    for opt in prop.get("anyOf", []):
        if "maxLength" in opt:
            return int(opt["maxLength"])
    return 255
def _infer_field_type(prop: dict[str, Any]) -> str:
    if "type" in prop:
        return str(prop["type"])
    for opt in prop.get("anyOf", []):
        if opt.get("type") and opt["type"] != "null":
            return str(opt["type"])
    return "string"


def _requires_auth_role(method: str, path: str) -> str:
    info = _PROTECTED_OPS.get((method.lower(), path))
    if not info:
        return "none"
    return str(info["role"])


def generate_field_negative_cases(openapi: dict[str, Any]) -> list[FieldNegativeCase]:
    """Generate systematic per-operation, per-field negative cases from openapi.json."""
    cases: list[FieldNegativeCase] = []
    paths = openapi.get("paths", {})

    for path, methods in paths.items():
        for method, op in methods.items():
            m_lower = method.lower()
            slug = _op_slug(m_lower, path)
            role = _requires_auth_role(m_lower, path)

            # 1. Path & Query parameters
            for param in op.get("parameters", []):
                p_name = param["name"]
                p_in = param["in"]
                p_schema = _resolve_schema(openapi, param.get("schema", {}))
                p_type = _infer_field_type(p_schema)
                p_req = bool(param.get("required", False))

                if p_in == "path":
                    path_payload = (
                        dict(_VALID_BODY_DEFAULTS["ProductCreate"])
                        if m_lower == "put" and "products" in path
                        else (dict(_VALID_BODY_DEFAULTS["ProductUpdate"]) if m_lower == "patch" else None)
                    )
                    if p_type == "integer":
                        cases.append(
                            FieldNegativeCase(
                                case_id=f"{slug}-{p_name}-wrong_type",
                                method=m_lower,
                                path=path,
                                location="path",
                                field_name=p_name,
                                case_kind="wrong_type",
                                payload=path_payload,
                                query_params=None,
                                path_override=path.replace(f"{{{p_name}}}", "not_an_int"),
                                needs_auth=role,
                                expected_statuses=(400, 422),
                            )
                        )
                        cases.append(
                            FieldNegativeCase(
                                case_id=f"{slug}-{p_name}-out_of_range",
                                method=m_lower,
                                path=path,
                                location="path",
                                field_name=p_name,
                                case_kind="out_of_range",
                                payload=path_payload,
                                query_params=None,
                                path_override=path.replace(f"{{{p_name}}}", "-1"),
                                needs_auth=role,
                                expected_statuses=(400, 404, 422),
                            )
                        )
                elif p_in == "query":
                    if p_req:
                        cases.append(
                            FieldNegativeCase(
                                case_id=f"{slug}-{p_name}-missing_required",
                                method=m_lower,
                                path=path,
                                location="query",
                                field_name=p_name,
                                case_kind="missing_required",
                                payload=None,
                                query_params={},
                                path_override=None,
                                needs_auth=role,
                                expected_statuses=(400, 422),
                            )
                        )
                    if p_type == "integer":
                        cases.append(
                            FieldNegativeCase(
                                case_id=f"{slug}-{p_name}-wrong_type",
                                method=m_lower,
                                path=path,
                                location="query",
                                field_name=p_name,
                                case_kind="wrong_type",
                                payload=None,
                                query_params={p_name: "abc"},
                                path_override=None,
                                needs_auth=role,
                                expected_statuses=(400, 422),
                            )
                        )
                        if "minimum" in p_schema:
                            bad_val = int(p_schema["minimum"]) - 1
                            cases.append(
                                FieldNegativeCase(
                                    case_id=f"{slug}-{p_name}-out_of_range_min",
                                    method=m_lower,
                                    path=path,
                                    location="query",
                                    field_name=p_name,
                                    case_kind="out_of_range",
                                    payload=None,
                                    query_params={p_name: bad_val},
                                    path_override=None,
                                    needs_auth=role,
                                    expected_statuses=(400, 422),
                                )
                            )
                        if "maximum" in p_schema:
                            bad_val = int(p_schema["maximum"]) + 1
                            cases.append(
                                FieldNegativeCase(
                                    case_id=f"{slug}-{p_name}-out_of_range_max",
                                    method=m_lower,
                                    path=path,
                                    location="query",
                                    field_name=p_name,
                                    case_kind="out_of_range",
                                    payload=None,
                                    query_params={p_name: bad_val},
                                    path_override=None,
                                    needs_auth=role,
                                    expected_statuses=(400, 422),
                                )
                            )
                    elif p_type == "string":
                        cases.append(
                            FieldNegativeCase(
                                case_id=f"{slug}-{p_name}-over_length",
                                method=m_lower,
                                path=path,
                                location="query",
                                field_name=p_name,
                                case_kind="over_length",
                                payload=None,
                                query_params={p_name: "x" * 2000},
                                path_override=None,
                                needs_auth=role,
                                expected_statuses=(200, 400, 422),
                            )
                        )

            # 2. Request Body schema fields
            req_body = op.get("requestBody")
            if not req_body:
                continue
            json_content = req_body.get("content", {}).get("application/json", {})
            raw_schema = json_content.get("schema", {})
            if not raw_schema:
                continue
            schema_name = raw_schema.get("$ref", "").split("/")[-1]
            schema = _resolve_schema(openapi, raw_schema)
            base_payload = dict(_VALID_BODY_DEFAULTS.get(schema_name, {}))
            required_fields = set(schema.get("required", []))
            props = schema.get("properties", {})

            for f_name, prop in props.items():
                f_type = _infer_field_type(prop)

                if f_name in required_fields:
                    p_miss = dict(base_payload)
                    p_miss.pop(f_name, None)
                    cases.append(
                        FieldNegativeCase(
                            case_id=f"{slug}-{f_name}-missing_required",
                            method=m_lower,
                            path=path,
                            location="body",
                            field_name=f_name,
                            case_kind="missing_required",
                            payload=p_miss,
                            query_params=None,
                            path_override=None,
                            needs_auth=role,
                            expected_statuses=(400, 422),
                        )
                    )

                # null (only when field is not explicitly nullable in ProductUpdate)
                if f_name in required_fields:
                    p_null = dict(base_payload)
                    p_null[f_name] = None
                    cases.append(
                        FieldNegativeCase(
                            case_id=f"{slug}-{f_name}-null",
                            method=m_lower,
                            path=path,
                            location="body",
                            field_name=f_name,
                            case_kind="null",
                            payload=p_null,
                            query_params=None,
                            path_override=None,
                            needs_auth=role,
                            expected_statuses=(400, 422),
                        )
                    )

                # wrong_type
                p_wt = dict(base_payload)
                p_wt[f_name] = "not_an_integer" if f_type == "integer" else 12345
                cases.append(
                    FieldNegativeCase(
                        case_id=f"{slug}-{f_name}-wrong_type",
                        method=m_lower,
                        path=path,
                        location="body",
                        field_name=f_name,
                        case_kind="wrong_type",
                        payload=p_wt,
                        query_params=None,
                        path_override=None,
                        needs_auth=role,
                        expected_statuses=(400, 422),
                    )
                )

                if f_type == "integer":
                    min_v = _extract_int_min(prop)
                    p_oob = dict(base_payload)
                    p_oob[f_name] = min_v - 1
                    cases.append(
                        FieldNegativeCase(
                            case_id=f"{slug}-{f_name}-out_of_range",
                            method=m_lower,
                            path=path,
                            location="body",
                            field_name=f_name,
                            case_kind="out_of_range",
                            payload=p_oob,
                            query_params=None,
                            path_override=None,
                            needs_auth=role,
                            expected_statuses=(400, 422),
                        )
                    )
                elif f_type == "string":
                    max_len = _extract_str_max(prop)
                    p_over = dict(base_payload)
                    p_over[f_name] = "a" * (max_len + 10)
                    cases.append(
                        FieldNegativeCase(
                            case_id=f"{slug}-{f_name}-over_length",
                            method=m_lower,
                            path=path,
                            location="body",
                            field_name=f_name,
                            case_kind="over_length",
                            payload=p_over,
                            query_params=None,
                            path_override=None,
                            needs_auth=role,
                            expected_statuses=(400, 422),
                        )
                    )
                    p_empty = dict(base_payload)
                    p_empty[f_name] = ""
                    cases.append(
                        FieldNegativeCase(
                            case_id=f"{slug}-{f_name}-empty_string",
                            method=m_lower,
                            path=path,
                            location="body",
                            field_name=f_name,
                            case_kind="empty_string",
                            payload=p_empty,
                            query_params=None,
                            path_override=None,
                            needs_auth=role,
                            expected_statuses=(400, 422),
                        )
                    )

            # extra_unknown_field (when schema forbids extras)
            if schema.get("additionalProperties") is False:
                p_extra = dict(base_payload)
                p_extra["unexpected_extra_field"] = "injected"
                cases.append(
                    FieldNegativeCase(
                        case_id=f"{slug}-body-extra_unknown_field",
                        method=m_lower,
                        path=path,
                        location="body",
                        field_name="body",
                        case_kind="extra_unknown_field",
                        payload=p_extra,
                        query_params=None,
                        path_override=None,
                        needs_auth=role,
                        expected_statuses=(400, 422),
                    )
                )

    return cases


def generate_auth_negative_cases() -> list[AuthNegativeCase]:
    """Generate systematic auth/authz negative cases for every protected operation."""
    cases: list[AuthNegativeCase] = []
    for (method, path), info in _PROTECTED_OPS.items():
        slug = _op_slug(method, path)
        schema_name = info["schema"]
        payload = dict(_VALID_BODY_DEFAULTS[schema_name]) if schema_name else None

        for auth_case, statuses in [
            ("no_token", (401, 403)),
            ("malformed_token", (401,)),
            ("expired_token", (401,)),
        ]:
            cases.append(
                AuthNegativeCase(
                    case_id=f"{slug}-auth-{auth_case}",
                    method=method,
                    path=path,
                    auth_case=auth_case,
                    payload=payload,
                    expected_statuses=statuses,
                )
            )
        if info["owner_check"]:
            cases.append(
                AuthNegativeCase(
                    case_id=f"{slug}-auth-other_user_token",
                    method=method,
                    path=path,
                    auth_case="other_user_token",
                    payload=payload,
                    expected_statuses=(403, 404),
                )
            )
        if info["role"] == "admin":
            cases.append(
                AuthNegativeCase(
                    case_id=f"{slug}-auth-wrong_role",
                    method=method,
                    path=path,
                    auth_case="wrong_role",
                    payload=payload,
                    expected_statuses=(403,),
                )
            )
    return cases
