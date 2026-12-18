from minicase import catalog


def test_id_for_is_case_insensitive():
    assert catalog.id_for("reporter_types", "physician") == 1


def test_label_for_unknown_is_none():
    assert catalog.label_for("reporter_types", 999) is None


def test_codelist_ids():
    assert catalog.codelist_ids("reporter_types") == {1, 2, 3, 4, 5}
