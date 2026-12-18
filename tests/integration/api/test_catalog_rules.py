"""Catalog rules enforced through the API, and rejected edits leaving saved data alone."""

from datetime import date, timedelta

import pytest

from tests.support.api import DEFAULT_SEED
from tests.support.db import case_row, event_rows
from tests.support.defects import defect_marks


def _patch(reviewer, case_id, body):
    return reviewer.patch(f"/cases/{case_id}", json=body)


def _get(reviewer, case_id):
    r = reviewer.get(f"/cases/{case_id}")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize(
    "age,status",
    [
        (0, 200),
        (-1, 422),
        (121, 422),
        pytest.param(120, 200, marks=defect_marks("F-06", fixed=True)),
    ],
)
def test_patient_age_boundaries(reviewer, seed_case, db_path, age, status):
    case_id = seed_case()["case_id"]
    r = _patch(reviewer, case_id, {"patient_age": age})
    assert r.status_code == status, r.text
    expected = age if status == 200 else 40
    assert _get(reviewer, case_id)["patient_age"] == expected
    assert case_row(db_path, case_id)["patient_age"] == expected


@pytest.mark.parametrize("offset,status", [(0, 200), (1, 422)], ids=["today", "tomorrow"])
def test_receipt_date_boundaries(reviewer, seed_case, db_path, offset, status):
    case_id = seed_case()["case_id"]
    value = (date.today() + timedelta(days=offset)).isoformat()
    r = _patch(reviewer, case_id, {"receipt_date": value})
    assert r.status_code == status, r.text
    expected = value if status == 200 else DEFAULT_SEED["receipt_date"]
    assert _get(reviewer, case_id)["receipt_date"] == expected
    assert case_row(db_path, case_id)["receipt_date"] == expected


@pytest.mark.parametrize("reporter,status", [(1, 200), (5, 200), (0, 422), (6, 422)])
def test_reporter_type_boundaries(reviewer, seed_case, db_path, reporter, status):
    case_id = seed_case()["case_id"]
    r = _patch(reviewer, case_id, {"reporter_type": reporter})
    assert r.status_code == status, r.text
    expected = reporter if status == 200 else DEFAULT_SEED["reporter_type"]
    assert _get(reviewer, case_id)["reporter_type"] == expected
    assert case_row(db_path, case_id)["reporter_type"] == str(expected)


@pytest.mark.parametrize(
    "char,length,status",
    [("x", 255, 200), ("x", 256, 422), ("é", 255, 200), ("é", 256, 422)],
    ids=["ascii-255", "ascii-256", "accent-255", "accent-256"],
)
def test_term_boundaries(reviewer, seed_case, db_path, char, length, status):
    case_id = seed_case()["case_id"]
    before = event_rows(db_path, case_id)
    event = {"term": char * length, "serious": False, "onset_date": "2025-01-07"}
    r = _patch(reviewer, case_id, {"events": [event]})
    assert r.status_code == status, r.text
    after = event_rows(db_path, case_id)
    assert len(_get(reviewer, case_id)["events"]) == len(after)
    if status == 200:
        assert len(after) == len(before) + 1
        assert event["term"] in [e["term"] for e in after.values()]
    else:
        assert after == before
        assert len(after) == 2


@pytest.mark.parametrize("onset,status", [("2015-01-10", 200), ("2015-01-09", 422)])
def test_onset_boundaries(reviewer, seed_case, db_path, onset, status):
    case_id = seed_case(receipt_date="2025-01-10")["case_id"]
    before = event_rows(db_path, case_id)
    event = {"term": "Dizziness", "serious": False, "onset_date": onset}
    r = _patch(reviewer, case_id, {"events": [event]})
    assert r.status_code == status, r.text
    after = event_rows(db_path, case_id)
    if status == 200:
        assert len(after) == len(before) + 1
        assert onset in [e["onset_date"] for e in after.values()]
    else:
        assert after == before


def test_rejected_edit_preserves_saved_data(reviewer, seed_case, db_path):
    case_id = seed_case()["case_id"]
    assert _patch(reviewer, case_id, {"patient_age": 41}).status_code == 200
    saved_row = case_row(db_path, case_id)
    saved_events = event_rows(db_path, case_id)
    assert saved_row["patient_age"] == 41

    r = _patch(reviewer, case_id, {"patient_age": 500, "reporter_type": 2})
    assert r.status_code == 422, r.text

    body = _get(reviewer, case_id)
    assert body["patient_age"] == 41
    assert body["reporter_type"] == 1
    row = case_row(db_path, case_id)
    assert row["patient_age"] == 41
    assert row["reporter_type"] == "1"
    assert row["updated_at"] == saved_row["updated_at"]
    assert event_rows(db_path, case_id) == saved_events


def test_clear_optional_age(reviewer, seed_case, db_path):
    case_id = seed_case()["case_id"]
    events_before = event_rows(db_path, case_id)
    r = _patch(reviewer, case_id, {"patient_age": None})
    assert r.status_code == 200, r.text
    row = case_row(db_path, case_id)
    assert row["patient_age"] is None
    assert row["receipt_date"] == DEFAULT_SEED["receipt_date"]
    assert row["reporter_type"] == str(DEFAULT_SEED["reporter_type"])
    assert event_rows(db_path, case_id) == events_before
    body = _get(reviewer, case_id)
    assert body["patient_age"] is None
    assert body["receipt_date"] == DEFAULT_SEED["receipt_date"]
    assert body["reporter_type"] == DEFAULT_SEED["reporter_type"]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"patient_age": True}, id="age-bool", marks=defect_marks("F-16", fixed=True)),
        pytest.param({"reporter_type": "2"}, id="reporter-string", marks=defect_marks("F-16", fixed=True)),
        pytest.param(
            {"events": [{"term": "X", "serious": "yes"}]}, id="event-serious-string",
            marks=defect_marks("F-16", fixed=True),
        ),
    ],
)
def test_strict_integer_types(reviewer, seed_case, db_path, body):
    case_id = seed_case()["case_id"]
    row_before = case_row(db_path, case_id)
    events_before = event_rows(db_path, case_id)
    api_before = _get(reviewer, case_id)

    r = _patch(reviewer, case_id, body)
    assert r.status_code == 422, r.text

    assert case_row(db_path, case_id) == row_before
    assert event_rows(db_path, case_id) == events_before
    assert _get(reviewer, case_id) == api_before


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"receipt_date": 0}, id="receipt-int", marks=defect_marks("F-16", fixed=True)),
        pytest.param({"receipt_date": "0"}, id="receipt-numeric-string", marks=defect_marks("F-16", fixed=True)),
        pytest.param(
            {"receipt_date": "2025-01-09T00:00:00"}, id="receipt-datetime", marks=defect_marks("F-16", fixed=True),
        ),
        pytest.param(
            {"events": [{"term": "X", "serious": False, "onset_date": "2025-01-05T00:00:00"}]},
            id="onset-datetime",
            marks=defect_marks("F-16", fixed=True),
        ),
    ],
)
def test_strict_date_types(reviewer, seed_case, db_path, body):
    case_id = seed_case()["case_id"]
    row_before = case_row(db_path, case_id)
    events_before = event_rows(db_path, case_id)
    api_before = _get(reviewer, case_id)

    r = _patch(reviewer, case_id, body)
    assert r.status_code == 422, r.text

    assert case_row(db_path, case_id) == row_before
    assert event_rows(db_path, case_id) == events_before
    assert _get(reviewer, case_id) == api_before
