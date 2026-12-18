"""Field-level comparison and scoring of extractor output against labels."""
from evaluation.matching import pair_events

OUTCOMES = ("correct", "wrong", "missing", "extra", "both_absent")
CORRECT, WRONG, MISSING, EXTRA, BOTH_ABSENT = OUTCOMES

SCALAR_FIELDS = ("receipt_date", "reporter_type", "patient_age")
EVENT_FIELDS = ("term", "serious", "onset_date")
FIELD_NAMES = SCALAR_FIELDS + tuple(f"events.{n}" for n in EVENT_FIELDS)


def compare(expected, actual) -> str:
    if type(expected) is type(actual) and expected == actual:
        return BOTH_ABSENT if expected is None else CORRECT
    if expected is None and actual is None:
        return BOTH_ABSENT
    if actual is None:
        return MISSING
    if expected is None:
        return EXTRA
    return WRONG


def _record(report, field, event_term, expected, actual, confidence, outcome):
    return {
        "report": report,
        "field": field,
        "event_term": event_term,
        "expected": expected,
        "actual": actual,
        "confidence": confidence,
        "outcome": outcome,
    }


def _cell(event: dict, name: str) -> dict:
    return event.get(name) or {}


def score_report(label: dict, extraction: dict, report: str) -> list[dict]:
    fields = extraction.get("fields", {})
    records = []
    for name in SCALAR_FIELDS:
        cell = fields.get(name) or {}
        expected, actual = label.get(name), cell.get("value")
        records.append(
            _record(report, name, None, expected, actual, cell.get("confidence"),
                    compare(expected, actual))
        )

    pairs, un_exp, un_pred = pair_events(label.get("events") or [], fields.get("events") or [])
    for exp_ev, pred_ev in pairs:
        term = exp_ev.get("term")
        for n in EVENT_FIELDS:
            cell = _cell(pred_ev, n)
            expected, actual = exp_ev.get(n), cell.get("value")
            if n == "term":
                # pairing guarantees equal normalized terms; a null term on both sides is absent
                outcome = BOTH_ABSENT if expected is None and actual is None else CORRECT
            else:
                outcome = compare(expected, actual)
            records.append(
                _record(report, f"events.{n}", term, expected, actual,
                        cell.get("confidence"), outcome)
            )
    for exp_ev in un_exp:
        for n in EVENT_FIELDS:
            expected = exp_ev.get(n)
            records.append(
                _record(report, f"events.{n}", exp_ev.get("term"), expected, None, None,
                        MISSING if expected is not None else BOTH_ABSENT)
            )
    for pred_ev in un_pred:
        term = _cell(pred_ev, "term").get("value")
        for n in EVENT_FIELDS:
            cell = _cell(pred_ev, n)
            actual = cell.get("value")
            records.append(
                _record(report, f"events.{n}", term, None, actual, cell.get("confidence"),
                        EXTRA if actual is not None else BOTH_ABSENT)
            )
    return records


def _score(counts: dict) -> float | None:
    denom = sum(counts[o] for o in (CORRECT, WRONG, MISSING, EXTRA))
    return counts[CORRECT] / denom if denom else None


def _empty() -> dict:
    return {o: 0 for o in OUTCOMES}


def summarize(records: list[dict]) -> dict:
    fields: dict = {}
    pooled = _empty()
    for r in records:
        fields.setdefault(r["field"], _empty())[r["outcome"]] += 1
        pooled[r["outcome"]] += 1
    for counts in fields.values():
        counts["score"] = _score(counts)
    pooled["score"] = _score(pooled)
    return {"fields": fields, "pooled": pooled}


def format_score(score: float | None) -> str:
    return "N/A" if score is None else f"{score:.3f}"


def high_confidence_errors(records: list[dict]) -> list[dict]:
    return [
        r for r in records
        if r["outcome"] in (WRONG, EXTRA) and r["actual"] is not None
        and r["confidence"] == "High"
    ]
