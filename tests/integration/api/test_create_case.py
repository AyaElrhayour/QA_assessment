"""POST /cases: drafts built from an extraction."""

import pytest

from tests.support.contract import assert_matches_contract, assert_matches_schema
from tests.support.db import case_count, case_row
from tests.support.defects import defect_marks, fixed_defect

SCALARS = ("receipt_date", "reporter_type", "patient_age")


def extraction(**fields) -> dict:
    """A contract-shaped extraction. Pass whole field objects to override defaults."""
    out = {name: {"value": None, "confidence": "Low"} for name in SCALARS}
    out["reporter_type"] = {"value": None, "label": None, "confidence": "Low"}
    out["events"] = []
    out.update(fields)
    return {"fields": out}


def event(term="Headache", serious=False, onset="2025-01-02") -> dict:
    return {
        "term": {"value": term, "confidence": "High"},
        "serious": {"value": serious, "confidence": "High"},
        "onset_date": {"value": onset, "confidence": "High"},
    }


def valid_fields() -> dict:
    return {
        "receipt_date": {"value": "2025-01-10", "confidence": "High"},
        "reporter_type": {"value": 1, "label": "Physician", "confidence": "High"},
        "patient_age": {"value": 40, "confidence": "High"},
        "events": [event()],
    }


def _create(reviewer, body):
    return reviewer.post("/cases", json=body)


def test_draft_with_nulls_is_created(reviewer):
    r = _create(reviewer, {"extraction": extraction()})
    assert_matches_contract(r, "/cases", "post", 201)
    body = r.json()
    assert body["receipt_date"] is None
    assert body["reporter_type"] is None
    assert body["patient_age"] is None
    assert body["events"] == []


def test_reviewer_completes_missing_required_values(reviewer):
    case_id = _create(reviewer, {"extraction": extraction()}).json()["case_id"]
    r = reviewer.patch(f"/cases/{case_id}", json={"receipt_date": "2025-01-10", "reporter_type": 1})
    assert r.status_code == 200, r.text
    got = reviewer.get(f"/cases/{case_id}").json()
    assert got["receipt_date"] == "2025-01-10"
    assert got["reporter_type"] == 1
    assert got["confidence"]["receipt_date"] == "Reviewed"
    assert got["confidence"]["reporter_type"] == "Reviewed"


F09 = defect_marks("F-09", fixed=True)


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param({"receipt_date": {"value": "2999-01-01", "confidence": "High"}}, marks=F09, id="future-receipt"),
        pytest.param({"patient_age": {"value": 121, "confidence": "High"}}, marks=F09, id="age-121"),
        pytest.param({"reporter_type": {"value": 6, "label": None, "confidence": "High"}}, marks=F09, id="reporter-6"),
        pytest.param({"events": [event(term="x" * 256)]}, marks=F09, id="term-256"),
        pytest.param({"receipt_date": {"value": "<img src=x>", "confidence": "High"}}, marks=F09, id="html-receipt"),
        pytest.param({"patient_age": {"value": "fifty", "confidence": "High"}}, marks=F09, id="age-string"),
        pytest.param({"patient_age": {"value": 40, "confidence": "Bogus"}}, marks=F09, id="bogus-confidence"),
        pytest.param(
            {"receipt_date": {"value": 0, "confidence": "High"}}, marks=defect_marks("F-16", fixed=True), id="receipt-int",
        ),
    ],
)
def test_invalid_supplied_value_rejected_and_no_case_created(reviewer, db_path, fields):
    before = case_count(db_path)
    r = _create(reviewer, {"extraction": extraction(**fields)})
    assert_matches_contract(r, "/cases", "post", 422)
    assert case_count(db_path) == before


def _without(key):
    f = valid_fields()
    del f[key]
    return {"extraction": {"fields": f}}


def _with(key, value):
    f = valid_fields()
    f[key] = value
    return {"extraction": {"fields": f}}


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"extraction": {"fields": {"events": ["x"]}}}, marks=defect_marks("F-10", fixed=True), id="event-not-object"),
        pytest.param(_with("receipt_date", "2025-01-10"), marks=defect_marks("F-10", fixed=True), id="field-is-string"),
        pytest.param(_without("patient_age"), marks=defect_marks("F-10", fixed=True), id="missing-age"),
    ],
)
def test_malformed_extraction_is_422_json(reviewer, body):
    r = _create(reviewer, body)
    assert r.status_code == 422, r.text
    assert r.headers.get("Content-Type", "").startswith("application/json")
    assert_matches_schema(r.json(), "Errors")


@fixed_defect("F-15")
def test_draft_onset_checked_when_receipt_completed(reviewer, db_path):
    fields = {
        "reporter_type": {"value": 1, "label": "Physician", "confidence": "High"},
        "patient_age": {"value": 40, "confidence": "High"},
        "events": [event(serious=False, onset="2010-01-01")],
    }
    r = _create(reviewer, {"extraction": extraction(**fields)})
    assert r.status_code == 201, r.text
    case_id = r.json()["case_id"]
    p = reviewer.patch(f"/cases/{case_id}", json={"receipt_date": "2025-01-10"})
    assert p.status_code == 422, p.text
    assert any(e.get("field") == "receipt_date" for e in p.json()["errors"]), p.text
    assert case_row(db_path, case_id)["receipt_date"] is None


def test_receipt_change_with_old_event_deleted_is_accepted(reviewer, db_path):
    fields = {
        "reporter_type": {"value": 1, "label": "Physician", "confidence": "High"},
        "patient_age": {"value": 40, "confidence": "High"},
        "events": [event(serious=False, onset="2010-01-01")],
    }
    r = _create(reviewer, {"extraction": extraction(**fields)})
    assert r.status_code == 201, r.text
    case_id = r.json()["case_id"]
    record_id = r.json()["events"][0]["record_id"]
    p = reviewer.patch(
        f"/cases/{case_id}",
        json={"receipt_date": "2025-01-10", "deleted_record_ids": [record_id]},
    )
    assert p.status_code == 200, p.text
    assert p.json()["events"] == []
    assert case_row(db_path, case_id)["receipt_date"] == "2025-01-10"


@fixed_defect("F-03")
def test_reporter_value_wins_over_label(reviewer):
    fields = {"reporter_type": {"value": 2, "label": "Lawyer", "confidence": "High"}}
    r = _create(reviewer, {"extraction": extraction(**fields)})
    assert r.status_code == 201, r.text
    assert r.json()["reporter_type"] == 2
