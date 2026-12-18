"""Markup cannot reach storage (F-12 is mitigated by the F-09 server-side validation).

The UI innerHTML sink itself is not exercised: the server now rejects every value that
would reach the case list."""

from tests.support.defects import fixed_defect

PAYLOAD = '<img src=x onerror="window.__xss=1">'


@fixed_defect("F-09")
def test_markup_in_extracted_date_is_rejected(reviewer):
    body = {"extraction": {"fields": {
        "receipt_date": {"value": PAYLOAD, "confidence": "High"},
        "reporter_type": {"value": None, "label": None, "confidence": "Low"},
        "patient_age": {"value": None, "confidence": "Low"},
        "events": [],
    }}}
    r = reviewer.post("/cases", json=body)
    assert r.status_code == 422, r.text
