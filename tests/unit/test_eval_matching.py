from evaluation.matching import pair_events
from evaluation.normalize import normalize_term


def pred(term, serious=True, onset=None):
    return {
        "term": {"value": term, "confidence": "High"},
        "serious": {"value": serious, "confidence": "High"},
        "onset_date": {"value": onset, "confidence": "High"},
    }


def exp(term, serious=True, onset=None):
    return {"term": term, "serious": serious, "onset_date": onset}


def test_normalize_keeps_punctuation():
    assert (
        normalize_term("  Rash (maculopapular)  on arms & legs ")
        == "rash (maculopapular) on arms & legs"
    )


def test_normalize_none_passthrough():
    assert normalize_term(None) is None


def test_pairing_ignores_order():
    expected = [exp("Fever"), exp("Rash")]
    predicted = [pred("rash"), pred("FEVER")]
    pairs, un_e, un_p = pair_events(expected, predicted)
    assert len(pairs) == 2 and not un_e and not un_p
    assert {e["term"] for e, _ in pairs} == {"Fever", "Rash"}
    for e, p in pairs:
        assert normalize_term(e["term"]) == normalize_term(p["term"]["value"])


def test_pairing_duplicates_one_to_one():
    expected = [exp("Fever"), exp("Fever")]
    predicted = [pred("Fever"), pred("fever"), pred("Fever")]
    pairs, un_e, un_p = pair_events(expected, predicted)
    assert len(pairs) == 2
    assert un_e == []
    assert len(un_p) == 1


def test_pairing_sorts_predicted_by_onset_then_serious():
    expected = [exp("Fever", onset="2024-01-01"), exp("Fever", onset="2024-02-01")]
    predicted = [pred("Fever", onset="2024-02-01"), pred("Fever", onset="2024-01-01")]
    pairs, _, _ = pair_events(expected, predicted)
    assert [(e["onset_date"], p["onset_date"]["value"]) for e, p in pairs] == [
        ("2024-01-01", "2024-01-01"),
        ("2024-02-01", "2024-02-01"),
    ]


def test_term_variant_is_unmatched_on_both_sides():
    pairs, un_e, un_p = pair_events([exp("Headache")], [pred("Head ache")])
    assert pairs == [] and len(un_e) == 1 and len(un_p) == 1


def test_duplicates_pair_by_same_key_regardless_of_arrival_order():
    # Labels and predictions arrive in opposite orders, with None onset/serious last.
    expected = [
        exp("Fever", serious=None, onset="2024-01-01"),
        exp("Fever", serious=True, onset=None),
        exp("Fever", serious=False, onset="2024-01-01"),
        exp("Fever", serious=True, onset="2024-02-01"),
    ]
    predicted = [
        pred("fever", serious=True, onset="2024-02-01"),
        pred("FEVER", serious=False, onset="2024-01-01"),
        pred("Fever", serious=True, onset=None),
        pred("fever", serious=None, onset="2024-01-01"),
    ]
    for exp_in, pred_in in ((expected, predicted), (expected[::-1], predicted[::-1])):
        pairs, un_e, un_p = pair_events(exp_in, pred_in)
        assert not un_e and not un_p
        for e, p in pairs:
            assert e["onset_date"] == p["onset_date"]["value"]
            assert e["serious"] == p["serious"]["value"]
