"""Stored markup must never execute in the case list (F-12, mitigated by the F-09 fix)."""

from tests.support.defects import known_defect

PAYLOAD = '<img src=x onerror="window.__xss=1">'


@known_defect("F-09")
def test_stored_markup_never_executes(reviewer, page):
    body = {"extraction": {"fields": {
        "receipt_date": {"value": PAYLOAD, "confidence": "High"},
        "reporter_type": {"value": None, "label": None, "confidence": "Low"},
        "patient_age": {"value": None, "confidence": "Low"},
        "events": [],
    }}}
    r = reviewer.post("/cases", json=body)
    if r.status_code == 201:
        case_id = r.json()["case_id"]
        page.goto("/")
        row = page.locator(f'tr[data-case-id="{case_id}"]')
        row.wait_for(state="visible")
        assert page.evaluate("window.__xss") is None
        assert row.locator("img").count() == 0
        assert PAYLOAD in row.inner_text()
    assert r.status_code == 422, r.text
