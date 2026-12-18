"""Reader may read but never write."""

import pytest

from tests.support.api import DEFAULT_SEED, load_document
from tests.support.db import case_count, case_row
from tests.support.defects import defect_marks

DRAFT = {"extraction": {"fields": {
    "receipt_date": {"value": None, "confidence": "Low"},
    "reporter_type": {"value": None, "label": None, "confidence": "Low"},
    "patient_age": {"value": None, "confidence": "Low"},
    "events": [],
}}}


def test_reader_can_read(reader, seed_case):
    case_id = seed_case()["case_id"]
    assert reader.get("/cases").status_code == 200
    assert reader.get(f"/cases/{case_id}").status_code == 200
    assert reader.get("/codelists/reporter_types").status_code == 200


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("post", "/extract", {"text": load_document("doc-01")}),
        ("post", "/cases", DRAFT),
        ("post", "/test-api/seed", DEFAULT_SEED),
        pytest.param("patch", "/cases/{case_id}", {"patient_age": 41}, marks=defect_marks("F-07", fixed=True)),
    ],
    ids=["extract", "create-case", "seed", "patch"],
)
def test_reader_denied_writes(reader, seed_case, db_path, method, path, body):
    case_id = seed_case()["case_id"]
    count_before = case_count(db_path)
    row_before = case_row(db_path, case_id)
    r = getattr(reader, method)(path.format(case_id=case_id), json=body)
    assert r.status_code == 403, r.text
    assert case_count(db_path) == count_before
    assert case_row(db_path, case_id) == row_before
