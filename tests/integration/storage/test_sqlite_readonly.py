"""Checks of what the app really stored, through a read-only SQLite connection."""

import sqlite3

import pytest

from tests.support.api import load_document
from tests.support.db import case_row, connect_ro, event_rows
from tests.support.defects import fixed_defect


def test_readonly_connection_cannot_write(db_path):
    conn = connect_ro(db_path)
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("INSERT INTO cases (case_id) VALUES ('MC-RO-TEST')")
    finally:
        conn.close()


def test_saved_age_matches_db_and_fresh_api(reviewer, seed_case, db_path):
    case_id = seed_case()["case_id"]
    assert reviewer.patch(f"/cases/{case_id}", json={"patient_age": 63}).status_code == 200
    got = reviewer.get(f"/cases/{case_id}").json()
    row = case_row(db_path, case_id)
    assert row["patient_age"] == 63 == got["patient_age"]
    assert row["updated_at"] == got["updated_at"]


def test_events_stored_by_record_id(reviewer, seed_case, db_path):
    case_id = seed_case()["case_id"]
    got = reviewer.get(f"/cases/{case_id}").json()
    rows = event_rows(db_path, case_id)
    assert len(rows) == len(got["events"]) > 0
    for ev in got["events"]:
        row = rows[ev["record_id"]]
        assert row["serious"] == int(ev["serious"])
        assert row["term"] == ev["term"]
        assert row["onset_date"] == ev["onset_date"]


@fixed_defect("F-03")
def test_extracted_case_stores_reporter_id(reviewer, extract, db_path):
    extraction = extract(load_document("doc-01"))
    r = reviewer.post("/cases", json={"extraction": extraction})
    assert r.status_code == 201, r.text
    case_id = r.json()["case_id"]
    assert case_row(db_path, case_id)["reporter_type"] == "1"
    assert reviewer.get(f"/cases/{case_id}").json()["reporter_type"] == 1
