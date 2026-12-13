"""OpenAPI 3.x JSON-schema contract validator using jsonschema."""

from __future__ import annotations

from typing import Any

import jsonschema


def validate_against_openapi(
    openapi_spec: dict[str, Any],
    path: str,
    method: str,
    status_code: str,
    payload: Any,
) -> None:
    """Validate a response JSON payload against the SUT's OpenAPI schema."""
    op = openapi_spec["paths"][path][method.lower()]
    schema = op["responses"][status_code]["content"]["application/json"]["schema"]

    # Embed OpenAPI components in the schema copy so local #/components/schemas/... $refs resolve
    schema_with_components = {**schema, "components": openapi_spec.get("components", {})}
    validator = jsonschema.Draft202012Validator(schema_with_components)
    validator.validate(payload)
