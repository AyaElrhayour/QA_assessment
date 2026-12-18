"""Known-defect markers. A known defect is a strict xfail: it flips to a failure once fixed."""

import pytest

FINDINGS = {
    "F-01": "UI term input allows 500 characters, catalog max is 255",
    "F-02": "Delete and edit in one save changes the wrong event row",
    "F-03": "Case created from extraction stores reporter label, not codelist ID",
    "F-04": "Save with event changes drops patient_age",
    "F-05": "Extractor reads dd/mm dates as mm/dd with High confidence",
    "F-06": "patient_age 120 rejected though catalog allows 0-120",
    "F-07": "Reader token can save a case",
    "F-08": "Concurrent creates fail with 500 (duplicate case ID)",
    "F-09": "POST /cases accepts invalid supplied values",
    "F-10": "Malformed extraction returns 500 instead of 422",
    "F-11": "UI saves unknown serious as false",
    "F-12": "Case list renders stored values as HTML",
    "F-13": "Create button has no error handling and allows double create",
    "F-14": "Role switch leaves the editor open",
    "F-15": "Changing receipt date does not recheck stored onset dates",
    "F-16": "Wrong value types accepted (bool age, string reporter or serious, non-ISO dates)",
    "F-17": "Unknown routes do not use the Errors shape",
    "F-18": 'Extractor reads "8 months" as age 8 with High confidence',
    "F-19": "Extractor returns random serious for hospitalisation wording",
}


def defect_marks(fid: str, fixed: bool = False) -> list[pytest.MarkDecorator]:
    marks = [pytest.mark.finding(fid)]
    if not fixed:
        reason = f"{fid}: {FINDINGS[fid]} (docs/FINDINGS.md#{fid.lower()})"
        marks.append(pytest.mark.xfail(strict=True, reason=reason))
    return marks


def _decorator(marks):
    def decorate(fn):
        for mark in marks:
            fn = mark(fn)
        return fn
    return decorate


def known_defect(fid: str):
    return _decorator(defect_marks(fid))


def fixed_defect(fid: str):
    return _decorator(defect_marks(fid, fixed=True))
