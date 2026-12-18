"""minicase.cases called directly against a throwaway SQLite file."""

import sqlite3

import pytest

import minicase.cases as cases
import minicase.db
from minicase.models import CasePatch, EventIn, SeedCase
from tests.support.defects import fixed_defect, known_defect


@pytest.fixture
def conn(tmp_path):
    c = sqlite3.connect(tmp_path / "t.db")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.executescript(minicase.db.SCHEMA)
    yield c
    c.close()


def _seed(conn):
    body = SeedCase(
        receipt_date="2025-01-10",
        reporter_type=1,
        patient_age=40,
        events=[
            EventIn(term="Headache", serious=False, onset_date="2025-01-05"),
            EventIn(term="Nausea", serious=True, onset_date="2025-01-06"),
            EventIn(term="Rash", serious=False, onset_date="2025-01-07"),
        ],
    )
    case_id = cases.seed_case(conn, body)
    conn.commit()
    events = cases.get_case(conn, case_id)["events"]
    ids = {e["term"]: e["record_id"] for e in events}
    return case_id, ids["Headache"], ids["Nausea"], ids["Rash"], _view(events)


def _view(events) -> dict:
    return {e["record_id"]: (e["term"], e["serious"], e["onset_date"]) for e in events}


def test_module_edit_only(conn):
    case_id, a, b, c, seeded = _seed(conn)
    edit = EventIn(record_id=c, term="Rash, generalised", serious=True, onset_date="2025-01-08")
    cases.update_case(conn, case_id, CasePatch(events=[edit]))
    got = _view(cases.get_case(conn, case_id)["events"])
    assert got == {a: seeded[a], b: seeded[b], c: ("Rash, generalised", True, "2025-01-08")}


@known_defect("F-02")
def test_module_delete_and_edit_keeps_rows_by_id(conn):
    case_id, a, b, c, seeded = _seed(conn)
    edit = EventIn(record_id=c, term="Rash, generalised", serious=True, onset_date="2025-01-07")
    cases.update_case(conn, case_id, CasePatch(events=[edit], deleted_record_ids=[b]))
    got = _view(cases.get_case(conn, case_id)["events"])
    assert got == {a: seeded[a], c: ("Rash, generalised", True, "2025-01-07")}


@fixed_defect("F-04")
def test_module_age_saved_with_event_change(conn):
    case_id, *_ = _seed(conn)
    new = EventIn(term="Dizziness", serious=False, onset_date="2025-01-09")
    cases.update_case(conn, case_id, CasePatch(patient_age=77, events=[new]))
    assert cases.get_case(conn, case_id)["patient_age"] == 77
