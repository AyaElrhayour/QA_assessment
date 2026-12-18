"""Known UI defects (UI-05 to UI-08). Each test asserts the correct behaviour."""

import json

from playwright.sync_api import Page, expect

from tests.e2e.review_page import ReviewPage
from harness.service import PROJECT_ROOT
from tests.support.api import load_document
from tests.support.defects import fixed_defect, known_defect

CATALOG = json.loads((PROJECT_ROOT / "catalog.json").read_text())
TERM_MAX = CATALOG["fields"]["events"]["items"]["term"]["rules"]["max_length"]


@fixed_defect("F-01")
def test_term_input_limit_matches_catalog(page: Page, seed_case):
    case_id = seed_case()["case_id"]
    rp = ReviewPage(page)
    rp.goto()
    rp.open_case(case_id)
    page.locator("#add-event").click()
    term = page.locator("#events tbody tr").last.get_by_label("Reported Term", exact=True)
    expect(term).to_have_attribute("maxlength", str(TERM_MAX))


@fixed_defect("F-07")
def test_reader_cannot_persist_edit(page: Page, reviewer, seed_case):
    case_id = seed_case()["case_id"]
    rp = ReviewPage(page)
    rp.goto()
    rp.select_role("Reader")
    rp.open_case(case_id)
    rp.set_patient_age("99")
    assert rp.save() == 403
    expect(rp.message()).to_contain_text("Save failed")
    r = reviewer.get(f"/cases/{case_id}")
    assert r.status_code == 200, r.text
    assert r.json()["patient_age"] == 40


@fixed_defect("F-14")
def test_role_switch_closes_editor(page: Page, seed_case):
    case_id = seed_case()["case_id"]
    rp = ReviewPage(page)
    rp.goto()
    rp.open_case(case_id)
    expect(page.locator("#editor")).to_be_visible()
    rp.select_role("Reader")
    expect(page.locator("#editor")).to_be_hidden()


@fixed_defect("F-11")
def test_unknown_serious_not_saved_as_false(page: Page, reviewer):
    extraction = {"fields": {
        "receipt_date": {"value": "2025-01-10", "confidence": "High"},
        "reporter_type": {"value": 1, "label": "Physician", "confidence": "High"},
        "patient_age": {"value": 40, "confidence": "High"},
        "events": [{
            "term": {"value": "Fall", "confidence": "High"},
            "serious": {"value": None, "confidence": "Low"},
            "onset_date": {"value": None, "confidence": "Low"},
        }],
    }}
    created = reviewer.post("/cases", json={"extraction": extraction})
    assert created.status_code == 201, created.text
    case_id = created.json()["case_id"]
    record_id = created.json()["events"][0]["record_id"]
    assert created.json()["events"][0]["serious"] is None

    rp = ReviewPage(page)
    rp.goto()
    rp.open_case(case_id)
    rp.edit_event(record_id, term="Fall from height")
    status = rp.save()

    assert status == 422
    expect(rp.message()).to_contain_text("serious")
    r = reviewer.get(f"/cases/{case_id}")
    assert r.status_code == 200, r.text
    assert r.json()["events"][0]["serious"] is None
    assert r.json()["events"][0]["term"] == "Fall"


@fixed_defect("F-13")
def test_failed_create_shows_error(page: Page):
    rp = ReviewPage(page)
    rp.goto()
    rp.extract_report(load_document("doc-01"))
    rp.select_role("Reader")
    page.locator("#create-btn").click()
    expect(page.locator("#extract-result")).to_contain_text("failed")


@fixed_defect("F-13")
def test_double_click_creates_one_case(page: Page, reviewer):
    rp = ReviewPage(page)
    rp.goto()
    rp.extract_report(load_document("doc-01"))
    before = len(reviewer.get("/cases").json())
    posts = []
    page.on("request", lambda req: posts.append(req.url)
            if req.method == "POST" and req.url.split("?")[0].endswith("/cases") else None)
    page.locator("#create-btn").dblclick()
    expect(page.locator("#case-id")).not_to_be_empty()
    page.wait_for_load_state("networkidle")
    assert len(posts) == 1
    assert len(reviewer.get("/cases").json()) == before + 1
