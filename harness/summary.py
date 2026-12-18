"""Print the run summary (Markdown) from the evidence files of one checks run."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JUNIT = ROOT / "test-results" / "junit.xml"
EVAL_DIR = ROOT / "reports" / "eval"
COVERAGE = ROOT / "reports" / "coverage" / "report.txt"
NA = "not available"


def _is_xfail(skipped: ET.Element) -> bool:
    text = f"{skipped.get('type', '')} {skipped.get('message', '')}".lower()
    return "xfail" in text


def pytest_section(path: Path = JUNIT) -> list[str]:
    lines = ["## pytest", ""]
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return lines + [NA, ""]
    passed = failed = errors = skipped = xfailed = 0
    failed_names: list[str] = []
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '')}"
        if case.find("failure") is not None:
            failed += 1
            failed_names.append(name)
        elif case.find("error") is not None:
            errors += 1
            failed_names.append(name)
        elif (sk := case.find("skipped")) is not None:
            if _is_xfail(sk):
                xfailed += 1
            else:
                skipped += 1
        else:
            passed += 1
    total = passed + failed + errors + skipped + xfailed
    lines += [
        "| total | passed | failed | errors | skipped | xfailed |",
        "|---|---|---|---|---|---|",
        f"| {total} | {passed} | {failed} | {errors} | {skipped} | {xfailed} |",
        "",
    ]
    if failed_names:
        lines += ["Failed tests:", ""] + [f"- `{n}`" for n in failed_names] + [""]
    return lines


def eval_section(eval_dir: Path = EVAL_DIR) -> list[str]:
    lines = ["## Extraction eval", ""]
    rows = []
    for f in sorted(eval_dir.glob("run-*/summary.json")):
        try:
            s = json.loads(f.read_text())
            p = s["pooled"]
            rows.append(f"| {s['run']} | {p['correct']} | {p['wrong']} | {p['missing']} | {p['extra']} | {p['score']:.4f} |")
        except (OSError, ValueError, KeyError, TypeError):
            rows.append(f"| {f.parent.name} | {NA} | | | | |")
    if not rows:
        return lines + [NA, ""]
    return lines + ["| run | correct | wrong | missing | extra | pooled score |", "|---|---|---|---|---|---|"] + rows + [""]


def gate_section(eval_dir: Path = EVAL_DIR) -> list[str]:
    lines = ["## Eval gate", ""]
    try:
        text = (eval_dir / "SUMMARY.md").read_text()
    except OSError:
        return lines + [NA, ""]
    m = re.search(r"^## GATE FAILED\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return lines + ["Eval gate: PASSED", ""]
    msgs = [x.strip() for x in m.group(1).splitlines() if x.strip()]
    return lines + ["Eval gate: FAILED"] + msgs + [""]


def coverage_section(path: Path = COVERAGE) -> list[str]:
    lines = ["## Coverage", ""]
    try:
        text = path.read_text()
    except OSError:
        return lines + [NA, ""]
    m = re.search(r"^TOTAL\s.*?(\d+(?:\.\d+)?%)\s*$", text, re.M)
    return lines + [f"Total (branch) coverage of app/minicase: {m.group(1)}" if m else NA, ""]


def main() -> None:
    out = ["# Run summary", ""] + pytest_section() + eval_section() + gate_section() + coverage_section()
    print("\n".join(out))


if __name__ == "__main__":
    main()
