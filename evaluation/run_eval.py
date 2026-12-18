"""Run the extraction eval through the real POST /extract endpoint.

Usage: python -m evaluation.run_eval --runs 3 --out reports/eval [--base-url URL]
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import requests

from evaluation.gate import POOLED_FLOOR, check_gate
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


def overall_md(summaries: list[dict]) -> str:
    n = len(summaries)

    def rng(scores):
        vals = [s for s in scores if s is not None]
        if not vals:
            return "N/A"
        return f"{format_score(min(vals))} - {format_score(max(vals))}"

    lines = ["# Extraction eval summary", "",
             f"{n} runs over {len(summaries[0]['reports'])} reports, scored through POST /extract.",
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
              "## High-confidence errors", ""]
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
        f"CI gate: pooled score >= 81/86 = {POOLED_FLOOR:.4f} on every run.", "",
        "- There are 87 label values. doc-04 patient_age is null on both sides, so it "
        "counts as both absent, which leaves 86 scored values.",
        "- Deterministic errors: doc-05 onset, doc-08 onset and doc-09 patient_age, all wrong.",
        "- Random: doc-03 and doc-07 `serious` is True (correct) or None (missing).",
        "- So the pooled score is in [81/86, 83/86] = [0.942, 0.965]. The lower bound "
        "holds on every run, so the gate is stable.",
        "", "## Release threshold", "", "To be completed in Task 27.", ""]
    return "\n".join(lines)


def evaluate(base_url: str, runs: int, out: Path) -> list[dict]:
    api = requests.Session()
    api.headers["Authorization"] = f"Bearer {REVIEWER_TOKEN}"
    names = report_names()
    if not names:
        raise RuntimeError("no documents found")
    summaries, outputs = [], {}
    for n in range(1, runs + 1):
        records_all = []
        for name in names:
            text = (PROJECT_ROOT / "documents" / f"{name}.txt").read_text()
            label = json.loads((PROJECT_ROOT / "expected" / f"{name}.json").read_text())
            resp = api.post(base_url + "/extract", json={"text": text}, timeout=30)
            if resp.status_code != 200:
                raise RuntimeError(f"run {n} {name}: POST /extract returned {resp.status_code}: {resp.text}")
            extraction = resp.json()
            records = score_report(label, extraction, name)
            records_all += records
            outputs[(n, "raw", name)] = dump(extraction)
            outputs[(n, "scored", name)] = dump(records)
        s = summarize(records_all)
        summary = {"run": n, "reports": names, **s,
                   "high_confidence_errors": high_confidence_errors(records_all)}
        summaries.append(summary)
        outputs[(n, "summary", "")] = summary
    failures = check_gate(summaries, expected_reports=len(names))
    if failures:
        raise GateFailure(failures)
    for (n, kind, name), content in outputs.items():
        d = out / f"run-{n}"
        if kind == "summary":
            d.mkdir(parents=True, exist_ok=True)
            (d / "summary.json").write_text(dump(content) + "\n")
            (d / "summary.md").write_text(run_summary_md(content))
        else:
            (d / kind).mkdir(parents=True, exist_ok=True)
            (d / kind / f"{name}.json").write_text(content + "\n")
    (out / "SUMMARY.md").write_text(overall_md(summaries))
    return summaries


class GateFailure(Exception):
    pass


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--out", default="reports/eval")
    p.add_argument("--base-url")
    a = p.parse_args(argv)
    out = Path(a.out)
    try:
        if a.base_url:
            summaries = evaluate(a.base_url.rstrip("/"), a.runs, out)
        else:
            with running_service(Path(tempfile.mkdtemp()), coverage=True) as svc:
                summaries = evaluate(svc.base_url, a.runs, out)
    except GateFailure as e:
        print("GATE FAILED:\n" + "\n".join(e.args[0]), file=sys.stderr)
        return 1
    except Exception as e:  # broken evaluator must not pass
        print(f"EVAL ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    for s in summaries:
        print(f"run-{s['run']}: pooled {format_score(s['pooled']['score'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
