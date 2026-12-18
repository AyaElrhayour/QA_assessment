from datetime import date, timedelta

import pytest

from minicase.validation import _minus_years, check_case, check_event
from tests.support.defects import known_defect

RECEIPT = date(2025, 1, 10)


def case_errors(age=None, receipt=RECEIPT, reporter=1):
    return check_case(receipt, reporter, age)


def event_errors(term="Headache", serious=True, onset=None, receipt=RECEIPT):
    return check_event(0, term, serious, onset, receipt)


def test_age_lower_boundary():
    assert case_errors(age=0) == []
    errors = case_errors(age=-1)
    assert [e["field"] for e in errors] == ["patient_age"]


@known_defect("F-06")
def test_age_upper_boundary_accepts_120():
    assert case_errors(age=120) == []


def test_age_above_max_rejected():
    errors = case_errors(age=121)
    assert [e["field"] for e in errors] == ["patient_age"]


def test_age_null_allowed():
    assert case_errors(age=None) == []


def test_receipt_today_ok_tomorrow_rejected():
    today = date.today()
    assert case_errors(receipt=today) == []
    errors = case_errors(receipt=today + timedelta(days=1))
    assert [e["field"] for e in errors] == ["receipt_date"]
    assert errors[0]["message"] == "must not be in the future"


def test_receipt_and_reporter_required():
    errors = check_case(None, None, None)
    assert {"field": "receipt_date", "message": "is required"} in errors
    assert {"field": "reporter_type", "message": "is required"} in errors


@pytest.mark.parametrize("reporter", [1, 5])
def test_reporter_codelist_accepts_bounds(reporter):
    assert case_errors(reporter=reporter) == []


@pytest.mark.parametrize("reporter", [0, 6])
def test_reporter_codelist_rejects_outside_bounds(reporter):
    errors = case_errors(reporter=reporter)
    assert errors == [{"field": "reporter_type", "message": f"unknown codelist ID {reporter}"}]


def test_term_length_boundary():
    assert event_errors(term="a" * 255) == []
    errors = event_errors(term="a" * 256)
    assert [e["field"] for e in errors] == ["events[0].term"]


def test_term_length_counts_characters():
    assert event_errors(term="é" * 255) == []
    errors = event_errors(term="é" * 256)
    assert [e["field"] for e in errors] == ["events[0].term"]


def test_term_blank_rejected():
    errors = event_errors(term="   ")
    assert errors == [{"field": "events[0].term", "message": "is required"}]


def test_serious_required():
    errors = event_errors(serious=None)
    assert errors == [{"field": "events[0].serious", "message": "is required"}]


def test_onset_ten_year_boundary():
    assert event_errors(onset=date(2015, 1, 10)) == []
    errors = event_errors(onset=date(2015, 1, 9))
    assert errors == [{"field": "events[0].onset_date", "message": "must not be before 2015-01-10"}]


def test_minus_years_leap_day():
    assert _minus_years(date(2024, 2, 29), 10) == date(2014, 2, 28)
