from evaluation.scoring import (
    OUTCOMES,
    compare,
    format_score,
    high_confidence_errors,
    score_report,
    summarize,
)


def field(value, conf="High"):
    return {"value": value, "confidence": conf}


def extraction(events=(), receipt="2024-01-01", rtype=1, age=30):
    return {
        "fields": {
            "receipt_date": field(receipt),
            "reporter_type": {"value": rtype, "label": "x", "confidence": "High"},
            "patient_age": field(age),
            "events": list(events),
        }
    }


def label(events=(), receipt="2024-01-01", rtype=1, age=30):
    return {
        "receipt_date": receipt,
        "reporter_type": rtype,
        "patient_age": age,
        "events": list(events),
    }


def pev(term, serious, onset, conf="High"):
    return {
        "term": field(term, conf),
        "serious": field(serious, conf),
        "onset_date": field(onset, conf),
    }


def by(records, name, term=None):
    return [
        r for r in records if r["field"] == name and (term is None or r["event_term"] == term)
    ]


def test_outcomes_constant():
    assert OUTCOMES == ("correct", "wrong", "missing", "extra", "both_absent")


def test_compare_distinguishes_false_zero_none():
    assert compare(False, 0) == "wrong"
    assert compare(0, None) == "missing"
    assert compare(None, False) == "extra"
    assert compare(None, None) == "both_absent"
    assert compare(1, 1) == "correct"
    assert compare(True, 1) == "wrong"


def test_scalar_records_shape():
    recs = score_report(label(), extraction(age=31), "doc-05")
    (age,) = by(recs, "patient_age")
    assert age == {
        "report": "doc-05",
        "field": "patient_age",
        "event_term": None,
        "expected": 30,
        "actual": 31,
        "confidence": "High",
        "outcome": "wrong",
    }


def test_matched_event_records():
    lab = label([{"term": "Fever", "serious": False, "onset_date": None}])
    ext = extraction([pev("fever", False, None)])
    recs = score_report(lab, ext, "doc-01")
    assert by(recs, "events.term", "Fever")[0]["outcome"] == "correct"
    assert by(recs, "events.serious", "Fever")[0]["outcome"] == "correct"
    assert by(recs, "events.onset_date", "Fever")[0]["outcome"] == "both_absent"


def test_unmatched_counts():
    lab = label([{"term": "Fever", "serious": False, "onset_date": None}])
    ext = extraction([pev("Rash", True, "2024-01-02")])
    recs = score_report(lab, ext, "doc-01")
    assert [r["outcome"] for r in by(recs, "events.term", "Fever")] == ["missing"]
    assert [r["outcome"] for r in by(recs, "events.serious", "Fever")] == ["missing"]
    assert [r["outcome"] for r in by(recs, "events.onset_date", "Fever")] == ["both_absent"]
    assert [r["outcome"] for r in by(recs, "events.term", "Rash")] == ["extra"]
    assert [r["outcome"] for r in by(recs, "events.serious", "Rash")] == ["extra"]
    assert [r["outcome"] for r in by(recs, "events.onset_date", "Rash")] == ["extra"]


def test_format_score():
    assert format_score(None) == "N/A"
    assert format_score(0.9417) == "0.942"


def rec(outcome, conf="High", actual="x", fld="patient_age"):
    return {
        "report": "d",
        "field": fld,
        "event_term": None,
        "expected": None,
        "actual": actual,
        "confidence": conf,
        "outcome": outcome,
    }


def test_pooled_score():
    recs = [rec("correct")] * 8 + [rec("wrong"), rec("missing", actual=None)]
    s = summarize(recs)
    assert s["pooled"]["score"] == 0.8
    assert s["fields"]["patient_age"]["correct"] == 8


def test_summary_counts_both_absent_but_excludes_from_score():
    s = summarize([rec("both_absent", actual=None), rec("correct")])
    f = s["fields"]["patient_age"]
    assert f["both_absent"] == 1
    assert f["score"] == 1.0


def test_score_none_for_empty_denominator():
    s = summarize([rec("both_absent", actual=None)])
    assert s["fields"]["patient_age"]["score"] is None
    assert s["pooled"]["score"] is None
    assert summarize([])["pooled"]["score"] is None


def test_high_confidence_errors_lists_only_high_wrong_or_extra():
    keep = [rec("wrong"), rec("extra")]
    drop = [
        rec("wrong", conf="Low"),
        rec("extra", conf="Low"),
        rec("correct"),
        rec("missing", actual=None),
        rec("wrong", actual=None),
        rec("both_absent", actual=None),
    ]
    assert high_confidence_errors(keep + drop) == keep


def test_null_term_on_both_sides_is_both_absent():
    lab = label([{"term": None, "serious": None, "onset_date": None}])
    ext = extraction([pev(None, None, None)])
    recs = score_report(lab, ext, "doc-01")
    assert [r["outcome"] for r in recs if r["field"] == "events.term"] == ["both_absent"]
