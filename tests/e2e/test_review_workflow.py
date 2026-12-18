"""Reviewer workflow. Every test proves persistence: reload, UI read, independent API read."""

from playwright.sync_api import Page

from tests.e2e.review_page import ReviewPage
from tests.support.api import load_document
from tests.support.defects import fixed_defect


def api_case(reviewer, case_id):
    r = reviewer.get(f"/cases/{case_id}")
    assert r.status_code == 200, r.text
    return r.json()


def api_events(case):
    return {e["record_id"]: {"term": e["term"], "serious": bool(e["serious"]), "onset_date": e["onset_date"]}
            for e in case["events"]}


def test_create_case_from_report(page: Page, reviewer):
    rp = ReviewPage(page)
    rp.goto()
    case_id = rp.create_from_report(load_document("doc-01"))
    rp.reload_and_open(case_id)

    scalars = rp.scalars()
    assert scalars == {"receipt_date": "2026-03-14", "reporter_type": "1", "patient_age": "54"}
    ui_events = rp.events()
    by_term = {e["term"]: (rid, e) for rid, e in ui_events.items()}
    assert len(ui_events) == 2
    assert set(by_term) == {"Severe headache", "Blurred vision"}

    case = api_case(reviewer, case_id)
    assert (case["receipt_date"], case["reporter_type"], case["patient_age"]) == ("2026-03-14", 1, 54)
    assert api_events(case) == ui_events
    expected = {
        "Severe headache": {"serious": False, "onset_date": "2026-03-10"},
        "Blurred vision": {"serious": False, "onset_date": "2026-03-11"},
    }
    assert {e["term"]: {"serious": e["serious"], "onset_date": e["onset_date"]}
            for e in ui_events.values()} == expected
    assert {e["term"]: {"serious": bool(e["serious"]), "onset_date": e["onset_date"]}
            for e in case["events"]} == expected
    api_by_term = {e["term"]: e for e in case["events"]}
    assert set(api_by_term) == set(by_term)
    for term, (rid, ui) in by_term.items():
        assert api_by_term[term]["record_id"] == rid
        assert ui["onset_date"] == api_by_term[term]["onset_date"]
        assert ui["onset_date"] is not None


def test_edit_scalar_survives_reload(page: Page, reviewer, seed_case):
    seeded = seed_case()
    case_id = seeded["case_id"]
    before = api_events(api_case(reviewer, case_id))
    rp = ReviewPage(page)
    rp.goto()
    rp.open_case(case_id)
    rp.set_patient_age("61")
    assert rp.save() == 200
    rp.reload_and_open(case_id)

    assert rp.scalars() == {"receipt_date": "2025-01-10", "reporter_type": "1", "patient_age": "61"}
    assert rp.events() == before
    case = api_case(reviewer, case_id)
    assert case["patient_age"] == 61
    assert (case["receipt_date"], case["reporter_type"]) == ("2025-01-10", 1)
    assert api_events(case) == before


def test_add_event_survives_reload(page: Page, reviewer, seed_case):
    case_id = seed_case()["case_id"]
    before = api_events(api_case(reviewer, case_id))
    rp = ReviewPage(page)
    rp.goto()
    rp.open_case(case_id)
    rp.add_event("Dizziness", True, "2025-01-08")
    assert rp.save() == 200
    rp.reload_and_open(case_id)

    new = {"term": "Dizziness", "serious": True, "onset_date": "2025-01-08"}
    for events in (rp.events(), api_events(api_case(reviewer, case_id))):
        added = {rid: e for rid, e in events.items() if rid not in before}
        assert list(added.values()) == [new]
        assert {rid: e for rid, e in events.items() if rid in before} == before
    assert rp.events() == api_events(api_case(reviewer, case_id))
    assert api_case(reviewer, case_id)["patient_age"] == 40


@fixed_defect("F-02")
def test_delete_and_edit_in_one_save(page: Page, reviewer, seed_case):
    events = [
        {"term": "Alpha", "serious": False, "onset_date": "2025-01-05"},
        {"term": "Bravo", "serious": True, "onset_date": "2025-01-06"},
        {"term": "Charlie", "serious": False, "onset_date": "2025-01-07"},
    ]
    case_id = seed_case(events=events)["case_id"]
    before = api_events(api_case(reviewer, case_id))
    ids = {e["term"]: rid for rid, e in before.items()}
    a, b, c = ids["Alpha"], ids["Bravo"], ids["Charlie"]
    rp = ReviewPage(page)
    rp.goto()
    rp.open_case(case_id)
    rp.delete_event(b)
    rp.edit_event(c, term="Charlie edited")
    assert rp.save() == 200
    rp.reload_and_open(case_id)

    expected = {a: before[a], c: {**before[c], "term": "Charlie edited"}}
    assert rp.events() == expected
    assert api_events(api_case(reviewer, case_id)) == expected
