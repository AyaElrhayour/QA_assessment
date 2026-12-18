"""CI gate for the extraction eval.

Floor derivation (pooled score over all ten reports, three runs):
  * There are 87 label values. doc-04 patient_age is null on both sides, so it
    counts as both absent, which leaves 86 scored values.
  * Deterministic errors: doc-05 onset, doc-08 onset and doc-09 patient_age are
    always wrong.
  * Random: doc-03 and doc-07 `serious` is True (correct) or None (missing).
  * So the pooled score is in [81/86, 83/86]. The gate uses the lower bound,
    which holds on every run, so it is stable and not flaky.
"""

POOLED_FLOOR = 81 / 86
EXPECTED_REPORTS = 10


def check_gate(run_summaries: list[dict], expected_reports: int = EXPECTED_REPORTS) -> list[str]:
    failures: list[str] = []
    if not run_summaries:
        return ["no runs were provided"]
    for i, run in enumerate(run_summaries, start=1):
        label = f"run-{run.get('run', i)}"
        n = len(run.get("reports") or [])
        if n != expected_reports:
            failures.append(f"{label}: scored {n} reports, expected {expected_reports}")
        score = (run.get("pooled") or {}).get("score")
        if score is None:
            failures.append(f"{label}: pooled score is undefined")
        elif score < POOLED_FLOOR:
            failures.append(
                f"{label}: pooled score {score:.4f} is below the floor {POOLED_FLOOR:.4f} (81/86)"
            )
    return failures
