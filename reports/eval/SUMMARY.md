# Extraction eval summary

Gate: passed.

3 runs completed, scored through POST /extract.

## Observed range across runs

| field | run 1 | run 2 | run 3 | min - max |
|---|---|---|---|---|
| receipt_date | 1.000 | 1.000 | 1.000 | 1.000 - 1.000 |
| reporter_type | 1.000 | 1.000 | 1.000 | 1.000 - 1.000 |
| patient_age | 0.889 | 0.889 | 0.889 | 0.889 - 0.889 |
| events.term | 1.000 | 1.000 | 1.000 | 1.000 - 1.000 |
| events.serious | 0.947 | 1.000 | 0.947 | 0.947 - 1.000 |
| events.onset_date | 0.895 | 0.895 | 0.895 | 0.895 - 0.895 |
| **pooled** | 0.953 | 0.965 | 0.953 | 0.953 - 0.965 |

Fields that vary between runs are the nondeterministic ones; the range is reported, not averaged away.

## Varying cells

- doc-03 events.serious (Shortness of breath): run 1 missing, run 2 correct, run 3 correct
- doc-07 events.serious (Fall with hip fracture): run 1 correct, run 2 correct, run 3 missing

## High-confidence errors

| report | field | expected | actual | runs |
|---|---|---|---|---|
| doc-05 | events.onset_date (Hepatic enzyme increased) | 2026-02-03 | 2026-03-02 | 3 of 3 |
| doc-08 | events.onset_date (Muscle pain) | 2026-06-05 | 2026-05-06 | 3 of 3 |
| doc-09 | patient_age | 0 | 8 | 3 of 3 |

## Floor derivation

CI gate: pooled score >= 81/86 = 0.9419 on every run.

- There are 87 label values. doc-04 patient_age is null on both sides, so it counts as both absent, which leaves 86 scored values.
- Deterministic errors: doc-05 onset, doc-08 onset and doc-09 patient_age, all wrong.
- Random: doc-03 and doc-07 `serious` is True (correct) or None (missing).
- So the pooled score is in [81/86, 83/86] = [0.942, 0.965]. The lower bound holds on every run, so the gate is stable.

## Matching rules

- Normalization of terms: NFC, strip, collapse whitespace, casefold. Punctuation is kept.
- Label events and predicted events are paired one-to-one by normalized term, irrespective of order.
- Duplicates within one normalized term: both sides are sorted by the same key, (onset_date as an ISO string with None last, serious with None last), and then paired in that order.
- An unmatched label event counts each of its non-null fields (term, serious, onset_date) as missing. An unmatched predicted event counts each of its non-null fields as extra. A null field on an unmatched event is both_absent.
- Null on both sides is both_absent and is left out of the score.
- Comparison is strict and typed: False, 0 and None are all different, and "1" is not 1.
- The reporter is compared by codelist ID.

## Release threshold

The CI gate above only guards against regression. It is a floor that the known extractor errors already sit on. It is not a release bar.

Proposed release threshold: pooled score >= 0.94 on every run, and no High-confidence wrong value in `events.onset_date` or `patient_age`.

Trade-off: the threshold would block today's extractor. The pooled range above is at or above 0.94 on every run, so the score condition alone would pass. The second condition fails: doc-05 and doc-08 onset dates and doc-09 age are High-confidence wrong values in every run. The date-order defect F-05 (European dd/mm read as mm/dd) is the main reason. A wrong date or age marked High is the error a reviewer is least likely to catch.
