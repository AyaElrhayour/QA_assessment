from minicase.cases import _reporter_id


def test_reporter_id_digits():
    assert _reporter_id("3") == 3


def test_reporter_id_label_fallback():
    assert _reporter_id("Physician") == 1


def test_reporter_id_none():
    assert _reporter_id(None) is None

