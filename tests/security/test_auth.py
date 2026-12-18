"""Every protected operation rejects missing or invalid credentials with 401 and the Errors shape."""

import pytest
import requests

from tests.support.contract import assert_matches_schema

EXTRACTION = {"fields": {
    "receipt_date": {"value": None, "confidence": "Low"},
    "reporter_type": {"value": None, "label": None, "confidence": "Low"},
    "patient_age": {"value": None, "confidence": "Low"},
    "events": [],
}}

# (method, path template, json body)
OPERATIONS = [
    ("GET", "/cases", None),
    ("GET", "/cases/{case_id}", None),
    ("PATCH", "/cases/{case_id}", {"patient_age": 41}),
    ("POST", "/cases", {"extraction": EXTRACTION}),
    ("POST", "/extract", {"text": "x"}),
    ("GET", "/codelists/reporter_types", None),
    ("POST", "/test-api/seed", {}),
]

CREDENTIALS = {
    "no-header": {},
    "wrong-scheme": {"Authorization": "Token reviewer-token-7f3a"},
    "wrong-token": {"Authorization": "Bearer wrong"},
}


@pytest.mark.parametrize("credentials", CREDENTIALS.values(), ids=CREDENTIALS.keys())
@pytest.mark.parametrize("method,path,body", OPERATIONS, ids=[f"{m} {p}" for m, p, _ in OPERATIONS])
def test_unauthenticated_request_is_401(base_url, seed_case, method, path, body, credentials):
    path = path.format(case_id=seed_case()["case_id"]) if "{case_id}" in path else path
    r = requests.request(method, base_url + path, json=body, headers=credentials, timeout=10)
    assert r.status_code == 401, r.text
    assert r.headers.get("Content-Type", "").startswith("application/json")
    assert_matches_schema(r.json(), "Errors")
