"""Responses match openapi.yaml, plus value checks."""

import re

from tests.support.api import DEFAULT_SEED, load_document
from tests.support.contract import assert_matches_contract, assert_matches_schema
from tests.support.defects import fixed_defect


def test_get_case_200(reviewer, seed_case):
    case = seed_case()
    r = reviewer.get(f"/cases/{case['case_id']}")
    assert_matches_contract(r, "/cases/{case_id}", "get", 200)
    body = r.json()
    assert body["case_id"] == case["case_id"]
    assert body["receipt_date"] == DEFAULT_SEED["receipt_date"]
    assert body["reporter_type"] == DEFAULT_SEED["reporter_type"]
    assert body["patient_age"] == DEFAULT_SEED["patient_age"]
    assert [e["term"] for e in body["events"]] == ["Headache", "Nausea"]


def test_list_cases_200(reviewer, seed_case):
    case = seed_case()
    r = reviewer.get("/cases")
    assert_matches_contract(r, "/cases", "get", 200)
    mine = [c for c in r.json() if c["case_id"] == case["case_id"]]
    assert len(mine) == 1
    assert mine[0]["event_count"] == 2


def test_create_case_201_from_real_extraction(reviewer, extract):
    extraction = extract(load_document("doc-01"))
    r = reviewer.post("/cases", json={"extraction": extraction})
    assert_matches_contract(r, "/cases", "post", 201)
    assert re.fullmatch(r"MC-\d{4}", r.json()["case_id"])


def test_patch_200(reviewer, seed_case):
    case = seed_case()
    r = reviewer.patch(f"/cases/{case['case_id']}", json={"patient_age": 41})
    assert_matches_contract(r, "/cases/{case_id}", "patch", 200)
    assert r.json()["patient_age"] == 41


def test_extract_200(reviewer):
    r = reviewer.post("/extract", json={"text": load_document("doc-01")})
    assert_matches_contract(r, "/extract", "post", 200)


def test_codelist_200(reviewer):
    r = reviewer.get("/codelists/reporter_types")
    assert_matches_contract(r, "/codelists/{name}", "get", 200)
    assert len(r.json()) > 0


def test_patch_422_errors_shape(reviewer, seed_case):
    case = seed_case()
    r = reviewer.patch(f"/cases/{case['case_id']}", json={"patient_age": 500})
    assert_matches_contract(r, "/cases/{case_id}", "patch", 422)
    assert r.json()["errors"][0]["field"] == "patient_age"


def test_get_unknown_case_404(reviewer):
    r = reviewer.get("/cases/MC-9999999")
    assert_matches_contract(r, "/cases/{case_id}", "get", 404)


def test_missing_token_401(anonymous):
    r = anonymous.get("/cases")
    assert_matches_contract(r, "/cases", "get", 401)


def test_reader_extract_403(reader):
    r = reader.post("/extract", json={"text": "anything"})
    assert_matches_contract(r, "/extract", "post", 403)


@fixed_defect("F-17")
def test_unknown_route_uses_errors_shape(reviewer):
    r = reviewer.get("/no-such-route")
    assert r.status_code == 404
    assert r.headers.get("Content-Type", "").startswith("application/json")
    assert_matches_schema(r.json(), "Errors")
