"""Validate responses against openapi.yaml."""

from functools import cache
from pathlib import Path

import requests
import yaml
from openapi_schema_validator import OAS30Validator, validate

SPEC_PATH = Path(__file__).resolve().parents[2] / "openapi.yaml"


@cache
def _spec() -> dict:
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


def assert_matches_contract(resp: requests.Response, path: str, method: str, status: int) -> None:
    assert resp.status_code == status, f"expected {status}, got {resp.status_code}: {resp.text}"
    content_type = resp.headers.get("Content-Type", "")
    assert content_type.startswith("application/json"), f"unexpected Content-Type {content_type!r}"
    spec = _spec()
    response = spec["paths"][path][method.lower()]["responses"][str(status)]
    if "$ref" in response:
        response = spec["components"]["responses"][response["$ref"].rsplit("/", 1)[-1]]
    schema = response["content"]["application/json"]["schema"]
    _validate(resp.json(), schema)


def assert_matches_schema(body, schema_name: str) -> None:
    """Validate a body against a named schema under components/schemas."""
    _validate(body, {"$ref": f"#/components/schemas/{schema_name}"})


def _validate(body, schema: dict) -> None:
    built = {**schema, "components": _spec()["components"]}
    validate(body, built, cls=OAS30Validator)
