"""Event patch semantics: edits, deletes and adds touch only the rows they name."""

from tests.support.db import case_row, event_rows
from tests.support.defects import fixed_defect, known_defect

THREE_EVENTS = [
    {"term": "Headache", "serious": False, "onset_date": "2025-01-05"},
    {"term": "Nausea", "serious": True, "onset_date": "2025-01-06"},
    {"term": "Rash", "serious": False, "onset_date": "2025-01-07"},
]


def _api_view(case: dict) -> dict:
    return {e["record_id"]: (e["term"], e["serious"], e["onset_date"]) for e in case["events"]}


def _db_view(db_path, case_id) -> dict:
    return {
        rid: (r["term"], None if r["serious"] is None else bool(r["serious"]), r["onset_date"])
        for rid, r in event_rows(db_path, case_id).items()
    }


def _seed_three(seed_case):
    case = seed_case(events=THREE_EVENTS)
    ids = {e["term"]: e["record_id"] for e in case["events"]}
    return case["case_id"], ids["Headache"], ids["Nausea"], ids["Rash"], _api_view(case)


def _patch(reviewer, case_id, body):
    return reviewer.patch(f"/cases/{case_id}", json=body)


def _unchanged(seeded, *record_ids):
    return {rid: seeded[rid] for rid in record_ids}


def _assert_view(reviewer, db_path, case_id, expected, response=None):
    """The API response, a fresh GET and the DB all show exactly `expected`."""
    if response is not None:
        assert _api_view(response) == expected
    got = reviewer.get(f"/cases/{case_id}")
    assert got.status_code == 200, got.text
    assert _api_view(got.json()) == expected
    assert _db_view(db_path, case_id) == expected


def test_edit_only_changes_that_row(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    edited = {"record_id": c, "term": "Rash, generalised", "serious": True, "onset_date": "2025-01-08"}
    r = _patch(reviewer, case_id, {"events": [edited]})
    assert r.status_code == 200, r.text
    expected = _unchanged(seeded, a, b) | {c: ("Rash, generalised", True, "2025-01-08")}
    _assert_view(reviewer, db_path, case_id, expected, r.json())


def test_delete_only(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    r = _patch(reviewer, case_id, {"deleted_record_ids": [b]})
    assert r.status_code == 200, r.text
    _assert_view(reviewer, db_path, case_id, _unchanged(seeded, a, c), r.json())
    assert b not in event_rows(db_path, case_id)


def test_add_only(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    new = {"term": "Dizziness", "serious": False, "onset_date": "2025-01-09"}
    r = _patch(reviewer, case_id, {"events": [new]})
    assert r.status_code == 200, r.text
    added = set(_api_view(r.json())) - {a, b, c}
    assert len(added) == 1
    new_id = added.pop()
    expected = _unchanged(seeded, a, b, c) | {new_id: ("Dizziness", False, "2025-01-09")}
    _assert_view(reviewer, db_path, case_id, expected, r.json())


def test_delete_and_add(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    new = {"term": "Dizziness", "serious": False, "onset_date": "2025-01-09"}
    r = _patch(reviewer, case_id, {"deleted_record_ids": [b], "events": [new]})
    assert r.status_code == 200, r.text
    added = set(_api_view(r.json())) - {a, b, c}
    assert len(added) == 1
    new_id = added.pop()
    expected = _unchanged(seeded, a, c) | {new_id: ("Dizziness", False, "2025-01-09")}
    _assert_view(reviewer, db_path, case_id, expected, r.json())
    assert b not in event_rows(db_path, case_id)


def test_delete_all_events(seed_case, reviewer, db_path):
    case_id, a, b, c, _ = _seed_three(seed_case)
    r = _patch(reviewer, case_id, {"deleted_record_ids": [a, b, c]})
    assert r.status_code == 200, r.text
    _assert_view(reviewer, db_path, case_id, {}, r.json())
    listing = reviewer.get("/cases")
    assert listing.status_code == 200
    entry = next(x for x in listing.json() if x["case_id"] == case_id)
    assert entry["event_count"] == 0


def test_unknown_record_id_rejected(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    before = case_row(db_path, case_id)
    unknown = max(a, b, c) + 100000
    bad_edit = {"record_id": unknown, "term": "Ghost", "serious": False, "onset_date": "2025-01-05"}
    r = _patch(reviewer, case_id, {"events": [bad_edit]})
    assert r.status_code == 422, r.text
    r = _patch(reviewer, case_id, {"deleted_record_ids": [unknown]})
    assert r.status_code == 422, r.text
    _assert_view(reviewer, db_path, case_id, seeded)
    assert case_row(db_path, case_id) == before


def test_record_id_of_other_case_rejected(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    other = seed_case(events=THREE_EVENTS)
    other_id = other["case_id"]
    other_seeded = _api_view(other)
    foreign = next(iter(other_seeded))
    before, other_before = case_row(db_path, case_id), case_row(db_path, other_id)

    edit = {"record_id": foreign, "term": "Hijacked", "serious": True, "onset_date": "2025-01-05"}
    r = _patch(reviewer, case_id, {"events": [edit]})
    assert r.status_code == 422, r.text
    r = _patch(reviewer, case_id, {"deleted_record_ids": [foreign]})
    assert r.status_code == 422, r.text

    _assert_view(reviewer, db_path, case_id, seeded)
    _assert_view(reviewer, db_path, other_id, other_seeded)
    assert case_row(db_path, case_id) == before
    assert case_row(db_path, other_id) == other_before


def test_punctuation_and_unicode_terms_round_trip(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    terms = ["Rash (maculopapular) on arms & legs", "Œdème du visage"]
    new = [{"term": t, "serious": False, "onset_date": "2025-01-09"} for t in terms]
    r = _patch(reviewer, case_id, {"events": new})
    assert r.status_code == 200, r.text
    added = {rid: v for rid, v in _api_view(r.json()).items() if rid not in (a, b, c)}
    assert sorted(v[0] for v in added.values()) == sorted(terms)
    expected = seeded | added
    _assert_view(reviewer, db_path, case_id, expected, r.json())


@known_defect("F-02")
def test_delete_and_edit_keeps_rows_by_id(seed_case, reviewer, db_path):
    case_id, a, b, c, seeded = _seed_three(seed_case)
    edited = {"record_id": c, "term": "Rash, generalised", "serious": True, "onset_date": "2025-01-07"}
    r = _patch(reviewer, case_id, {"deleted_record_ids": [b], "events": [edited]})
    assert r.status_code == 200, r.text
    expected = _unchanged(seeded, a) | {c: ("Rash, generalised", True, "2025-01-07")}
    _assert_view(reviewer, db_path, case_id, expected, r.json())
    assert b not in event_rows(db_path, case_id)


@fixed_defect("F-04")
def test_age_saved_with_event_change(seed_case, reviewer, db_path):
    case = seed_case()
    case_id = case["case_id"]
    new = {"term": "Dizziness", "serious": False, "onset_date": "2025-01-09"}
    r = _patch(reviewer, case_id, {"patient_age": 77, "events": [new]})
    assert r.status_code == 200, r.text
    assert r.json()["patient_age"] == 77
    assert case_row(db_path, case_id)["patient_age"] == 77
