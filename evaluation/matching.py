"""One-to-one pairing of label events with predicted events by normalized term."""
from collections import defaultdict

from evaluation.normalize import normalize_term


def _value(event: dict, name: str):
    return (event.get(name) or {}).get("value")


def _sort_key(onset, serious):
    """(onset ISO string, None last), (serious, None last)."""
    return (onset is None, onset or "", serious is None, 0 if serious is None else int(serious))


def _label_key(event: dict):
    return _sort_key(event.get("onset_date"), event.get("serious"))


def _predicted_key(event: dict):
    return _sort_key(_value(event, "onset_date"), _value(event, "serious"))


def pair_events(expected: list[dict], predicted: list[dict]):
    """Return (pairs, unmatched_expected, unmatched_predicted).

    Expected events are label events (plain values); predicted events are
    extractor events ({"value", "confidence"} per field).
    """
    exp_groups: dict = defaultdict(list)
    for i, e in enumerate(expected):
        exp_groups[normalize_term(e.get("term"))].append(i)
    pred_groups: dict = defaultdict(list)
    for j, p in enumerate(predicted):
        pred_groups[normalize_term(_value(p, "term"))].append(j)

    pairs: list[tuple[dict, dict]] = []
    used_e: set[int] = set()
    used_p: set[int] = set()
    for key, e_idx in exp_groups.items():
        e_idx = sorted(e_idx, key=lambda i: _label_key(expected[i]))
        p_idx = sorted(pred_groups.get(key, []), key=lambda j: _predicted_key(predicted[j]))
        for i, j in zip(e_idx, p_idx):
            pairs.append((expected[i], predicted[j]))
            used_e.add(i)
            used_p.add(j)
    unmatched_expected = [e for i, e in enumerate(expected) if i not in used_e]
    unmatched_predicted = [p for j, p in enumerate(predicted) if j not in used_p]
    return pairs, unmatched_expected, unmatched_predicted
