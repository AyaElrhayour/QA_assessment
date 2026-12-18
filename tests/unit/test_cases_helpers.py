from minicase.cases import _plain, _reporter_id
from tests.support.defects import known_defect


def test_reporter_id_digits():
    assert _reporter_id("3") == 3


def test_reporter_id_label_fallback():
    assert _reporter_id("Physician") == 1


def test_reporter_id_none():
    assert _reporter_id(None) is None


@known_defect("F-03")
def test_plain_reporter_returns_codelist_id():
    assert _plain({"value": 2, "label": "Lawyer", "confidence": "High"}) == 2
