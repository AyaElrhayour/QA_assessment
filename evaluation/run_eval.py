"""Run the extraction eval through the real POST /extract endpoint.

Usage: python -m evaluation.run_eval --runs 3 --out reports/eval [--base-url URL]
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import requests

from evaluation import gate
from evaluation.gate import EXPECTED_REPORTS, POOLED_FLOOR
from evaluation.scoring import (
    FIELD_NAMES, OUTCOMES, format_score, high_confidence_errors, score_report, summarize,
)
from harness.service import PROJECT_ROOT, running_service
from tests.support.api import REVIEWER_TOKEN

HEADERS = ("C", "W", "M", "E", "both absent", "score")


def dump(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def report_names() -> list[str]:
    return sorted(p.stem for p in (PROJECT_ROOT / "documents").glob("doc-*.txt"))


def _fmt(v) -> str:
    return "" if v is None else str(v)


def counts_row(name: str, c: dict) -> str:
    cells = [str(c[o]) for o in OUTCOMES] + [format_score(c["score"])]
    return f"| {name} | " + " | ".join(cells) + " |"


def table_header(first: str) -> list[str]:
    return [f"| {first} | " + " | ".join(HEADERS) + " |",
            "|---|" + "---|" * len(HEADERS)]


def high_table(errors: list[dict]) -> list[str]:
    lines = ["| report | field | expected | actual |", "|---|---|---|---|"]
    for r in errors:
        field = r["field"] + (f" ({r['event_term']})" if r["event_term"] else "")
        lines.append(f"| {r['report']} | {field} | {_fmt(r['expected'])} | {_fmt(r['actual'])} |")
    if not errors:
        lines.append("| (none) | | | |")
    return lines


def run_summary_md(s: dict) -> str:
    lines = [f"# Run {s['run']}", "", f"Reports scored: {len(s['reports'])}", ""]
    lines += table_header("field")
    for name in FIELD_NAMES:
        if name in s["fields"]:
            lines.append(counts_row(name, s["fields"][name]))
    lines.append(counts_row("**pooled**", s["pooled"]))
    lines += ["", "## High-confidence errors", ""] + high_table(s["high_confidence_errors"])
    return "\n".join(lines) + "\n"


def error_key(r: dict) -> tuple:
    return (r["report"], r["field"], r["event_term"], str(r["expected"]), str(r["actual"]))


def overall_md(summaries: list[dict], failures: list[str], varying: list[str]) -> str:
    n = len(summaries)

    def rng(scores):
        vals = [s for s in scores if s is not None]
        if not vals:
            return "N/A"
        return f"{format_score(min(vals))} - {format_score(max(vals))}"

    lines = ["# Extraction eval summary", ""]
    if failures:
        lines += ["## GATE FAILED", ""] + [f"- {m}" for m in failures] + [""]
    else:
        lines += ["Gate: passed.", ""]
    lines += [
             f"{n} runs completed, scored through POST /extract.",
             "", "## Observed range across runs", ""]
    lines += ["| field | " + " | ".join(f"run {s['run']}" for s in summaries) + " | min - max |",
              "|---|" + "---|" * (n + 1)]
    names = [f for f in FIELD_NAMES if any(f in s["fields"] for s in summaries)]
    for name in names + ["pooled"]:
        scores = [(s["pooled"] if name == "pooled" else s["fields"].get(name, {})).get("score")
                  for s in summaries]
        label = "**pooled**" if name == "pooled" else name
        lines.append(f"| {label} | " + " | ".join(format_score(x) for x in scores)
                     + f" | {rng(scores)} |")
    lines += ["", "Fields that vary between runs are the nondeterministic ones; "
              "the range is reported, not averaged away.", "",
              "## Varying cells", ""]
    lines += varying or ["(none: every cell has the same outcome in every run)"]
    lines += ["", "## High-confidence errors", ""]
    seen: dict = {}
    for s in summaries:
        for r in s["high_confidence_errors"]:
            seen.setdefault(error_key(r), [r, 0])[1] += 1
    lines += ["| report | field | expected | actual | runs |", "|---|---|---|---|---|"]
    for r, count in seen.values():
        field = r["field"] + (f" ({r['event_term']})" if r["event_term"] else "")
        lines.append(f"| {r['report']} | {field} | {_fmt(r['expected'])} | "
                     f"{_fmt(r['actual'])} | {count} of {n} |")
    if not seen:
        lines.append("| (none) | | | | |")
    lines += [
        "", "## Floor derivation", "",
        f"CI gate: pooled score >= 81/86 = {81 / 86:.4f} on every run.", "",
        "- There are 87 label values. doc-04 patient_age is null on both sides, so it "
        "counts as both absent, which leaves 86 scored values.",
        "- Deterministic errors: doc-05 onset, doc-08 onset and doc-09 patient_age, all wrong.",
        "- Random: doc-03 and doc-07 `serious` is True (correct) or None (missing).",
        "- So the pooled score is in [81/86, 83/86] = [0.942, 0.965]. The lower bound "
        "holds on every run, so the gate is stable.",
        "", "## Matching rules", "",
        "- Normalization of terms: NFC, strip, collapse whitespace, casefold. "
        "Punctuation is kept.",
        "- Label events and predicted events are paired one-to-one by normalized term, "
        "irrespective of order.",
        "- Duplicates within one normalized term: both sides are sorted by the same key, "
        "(onset_date as an ISO string with None last, serious with None last), and "
        "then paired in that order.",
        "- An unmatched label event counts each of its non-null fields (term, serious, "
        "onset_date) as missing. An unmatched predicted event counts each of its "
        "non-null fields as extra. A null field on an unmatched event is both_absent.",
        "- Null on both sides is both_absent and is left out of the score.",
        "- Comparison is strict and typed: False, 0 and None are all different, and "
        '"1" is not 1.',
        "- The reporter is compared by codelist ID.",
        "", "## Release threshold", "",
        "The CI gate above only guards against regression. It is a floor that the "
        "known extractor errors already sit on. It is not a release bar.",
        "",
        "Proposed release threshold: pooled score >= 0.94 on every run, and no "
        "High-confidence wrong value in `events.onset_date` or `patient_age`.",
        "",
        "Trade-off: the threshold would block today's extractor. The pooled range "
        "above is at or above 0.94 on every run, so the score condition alone would "
        "pass. The second condition fails: doc-05 and doc-08 onset dates and doc-09 "
        "age are High-confidence wrong values in every run. The date-order defect "
        "F-05 (European dd/mm read as mm/dd) is the main reason. A wrong date or "
        "age marked High is the error a reviewer is least likely to catch.",
        ""]
    return "\n".join(lines)


def varying_cells(scored: list[list[dict]]) -> list[str]:
    cells: dict = {}
    for n, records in enumerate(scored, start=1):
        for rec in records:
            key = (rec["report"], rec["field"], str(rec["event_term"]))
            cells.setdefault(key, {})[n] = rec["outcome"]
    lines = []
    for (rep, field, term), by_run in sorted(cells.items()):
        if len(set(by_run.values())) > 1:
            label = field + (f" ({term})" if term != "None" else "")
            lines.append(f"- {rep} {label}: " + ", ".join(f"run {k} {v}" for k, v in by_run.items()))
    return lines


def write_outputs(out: Path, summaries, scored_runs, raw_runs, failures) -> None:
    for summary, scored, raw in zip(summaries, scored_runs, raw_runs):
        d = out / f"run-{summary['run']}"
        (d / "raw").mkdir(parents=True, exist_ok=True)
        (d / "scored").mkdir(parents=True, exist_ok=True)
        for name, text in raw.items():
            (d / "raw" / f"{name}.json").write_text(text)
        for name, records in scored.items():
            (d / "scored" / f"{name}.json").write_text(dump(records) + "\n")
        (d / "summary.json").write_text(dump(summary) + "\n")
        (d / "summary.md").write_text(run_summary_md(summary))
    out.mkdir(parents=True, exist_ok=True)
    varying = varying_cells([[r for rs in s.values() for r in rs] for s in scored_runs])
    (out / "SUMMARY.md").write_text(overall_md(summaries, failures, varying))


def evaluate(base_url: str, runs: int, out: Path) -> list[str]:
    """Run the eval, always write what completed, return gate/error failures."""
    api = requests.Session()
    api.headers["Authorization"] = f"Bearer {REVIEWER_TOKEN}"
    names = report_names()
    summaries, scored_runs, raw_runs, failures = [], [], [], []
    try:
        for n in range(1, runs + 1):
            scored, raw = {}, {}
            for name in names:
                text = (PROJECT_ROOT / "documents" / f"{name}.txt").read_text()
                label = json.loads((PROJECT_ROOT / "expected" / f"{name}.json").read_text())
                resp = api.post(base_url + "/extract", json={"text": text}, timeout=30)
                if resp.status_code != 200:
                    raise RuntimeError(
                        f"run {n} {name}: POST /extract returned {resp.status_code}: {resp.text}")
                raw[name] = resp.text  # exactly as received
                scored[name] = score_report(label, resp.json(), name)
            records = [r for rs in scored.values() for r in rs]
            summaries.append({"run": n, "reports": names, **summarize(records),
                              "high_confidence_errors": high_confidence_errors(records)})
            scored_runs.append(scored)
            raw_runs.append(raw)
    except Exception as e:
        failures.append(f"evaluator error: {type(e).__name__}: {e}")
    if summaries:
        failures += gate.check_gate(summaries, expected_reports=EXPECTED_REPORTS)
        write_outputs(out, summaries, scored_runs, raw_runs, failures)
    return failures


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--out", default="reports/eval")
    p.add_argument("--base-url")
    a = p.parse_args(argv)
    if a.runs < 1:
        p.error("--runs must be at least 1")
    out = Path(a.out)
    try:
        if a.base_url:
            failures = evaluate(a.base_url.rstrip("/"), a.runs, out)
        else:
            with running_service(Path(tempfile.mkdtemp()), coverage=True) as svc:
                failures = evaluate(svc.base_url, a.runs, out)
    except Exception as e:  # broken evaluator must not pass
        print(f"EVAL ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    if failures:
        print("EVAL FAILED:\n" + "\n".join(failures), file=sys.stderr)
        return 1
    for line in sorted(p_.name for p_ in out.glob("run-*")):
        s = json.loads((out / line / "summary.json").read_text())
        print(f"{line}: pooled {format_score(s['pooled']['score'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
