# MiniCase

Read **MiniCase-SDET-Exercise.pdf** in this directory for the assignment and scoring. MiniCase is a local web app for reviewing fictional drug-safety reports. Its extractor runs locally with no model account or API key.

## Run the starter

Run commands from the directory containing this README. Use either setup below. The review page is at http://127.0.0.1:8000/ and the health check is at http://127.0.0.1:8000/health. Both methods use `data/minicase.db` in this directory by default.

**Docker Compose**

```sh
docker compose up --build
```

Stop with Ctrl+C. To remove the exercise container and network after stopping, run `docker compose down`. The SQLite file lives in the host-side `data/` directory.

**Local Python** (Python 3.12 is the verified version)

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r app/requirements.txt
python -m uvicorn minicase.main:app --app-dir app --host 127.0.0.1 --port 8000
```

On Windows, use `py -3.12 -m venv .venv` and activate with `.venv\Scripts\Activate.ps1` in PowerShell. Continue with the same pip and Uvicorn commands. To select a separate SQLite file, set `MINICASE_DB` to its absolute path before starting the local server.

## Explore the workflow

1. Open the review page as Reviewer. Paste the contents of `documents/doc-01.txt`, select **Extract**, then **Create case**.
2. Read the case ID. Edit a field, select **Save**, reload and reopen the case. Events can be added and removed in the editor.
3. Compare the result with a fresh API read. To inspect storage, open the host file read-only from the starter directory, for example `sqlite3 "file:data/minicase.db?mode=ro"`.

The API uses `Authorization: Bearer <token>` for the operations in `openapi.yaml` except `GET /health`. The public web page includes the two fictional demo tokens in its role selector.

| Role | Sandbox token | Intended access |
| --- | --- | --- |
| Reviewer | `reviewer-token-7f3a` | Read and write |
| Reader | `reader-token-2c9d` | Read only |

| Resource | Purpose |
| --- | --- |
| `openapi.yaml` | Versioned HTTP contract. Interactive generated docs are at `/docs`. |
| `catalog.json` | Field meanings, limits, required values and code IDs. |
| `documents/`, `expected/` | Ten synthetic input reports and independently supplied reference values. |
| `app/`, `web/` | FastAPI service, local extractor and browser UI. |
| `tests/`, `pyproject.toml` | The test suite (unit, integration, security, e2e, perf, plus shared support code and fixtures) and the test dependencies. |
| `POST /test-api/seed` | Set up an independently identifiable valid case; returns the generated case and IDs. |
| `POST /test-api/reset` | Clears the **whole** instance. Use only on a disposable instance you own, outside concurrent tests. |

For Python-based browser testing, one starting point is `python -m pip install pytest pytest-playwright requests pyyaml`, followed by `python -m playwright install chromium`. The submission setup is below.

## Test suite

### Prerequisites and setup

- Python 3.12 (CI) or later. Python 3.14 was used locally.
- Chromium for Playwright.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
```

### Run everything

```sh
PYTHON=.venv/bin/python bash scripts/run_checks.sh
```

The script starts an isolated service, runs pytest under coverage, runs the extraction eval three times, combines coverage and writes `reports/RUN_SUMMARY.md`. It runs every step even if one fails, and exits nonzero if any step failed. In CI, run it without `PYTHON` (`.github/workflows/ci.yml`).

### Test levels

| Level | What | Example |
|---|---|---|
| unit | Validation, catalog helpers, eval scoring and gate | `pytest -m unit` |
| integration | API contract, catalog rules, event patching, SQLite checks | `pytest -m integration` |
| security | Authentication, roles, stored markup | `pytest -m security` |
| e2e | Playwright browser workflow and UI defects | `pytest -m e2e` |
| perf | Concurrent creates, latency smoke test | `pytest -m perf` |

Select one finding with `pytest --finding F-02`. Run known-defect tests as plain tests with `pytest --runxfail`.

### What makes each gate fail

- A failed or errored test fails pytest.
- A strict xfail that unexpectedly passes (XPASS) fails the run. It means a known defect was fixed and its marker must be removed.
- The eval gate fails if the pooled score of any run is below 81/86 (0.9419), if fewer than 10 reports are scored in a run, or if the evaluator errors or produces no output.
- Coverage fails if the backend total is below `fail_under` in `.coveragerc`.
- A missing interpreter or dependency fails the step that needs it. The service also fails the tests if it never becomes healthy.

### Coverage

Backend statement and branch coverage of `app/minicase`, measured on the running service and the in-process unit tests: 96% (`reports/coverage/report.txt`). `fail_under` is 92. Frontend JavaScript (`web/`) is not measured; browser tests cover it without a line count. Coverage shows which lines ran, not what was asserted. F-02's code ran under passing tests while the defect was live. Use the risk map for that.

### Evidence and documents

- [Risk map](docs/RISK_MAP.md)
- [Findings F-01 to F-19, with status and assumptions](docs/FINDINGS.md)
- [F-02 write-up](docs/DEFECT-F-02.md) and before/after captures in `reports/defects/`
- Eval summaries: [overall and release threshold](reports/eval/SUMMARY.md), [matching rules](reports/eval/SUMMARY.md#matching-rules), [run 1](reports/eval/run-1/summary.md), [run 2](reports/eval/run-2/summary.md), [run 3](reports/eval/run-3/summary.md)
- [Run summary](reports/RUN_SUMMARY.md)

### Why `/test-api/reset` is never called

It clears the whole instance. Each test creates its own records and finds them by returned ID. The service runs on its own database in a temporary directory, so no reset is needed.

### CI

- Latest green run on the fully fixed code (commit 7be811b, 157 passed): https://github.com/AyaElrhayour/QA_assessment/actions/runs/50381850924
- First green run, on the tests-only starter reference (commit 96335c0): https://github.com/AyaElrhayour/QA_assessment/actions/runs/50365685997
- Final run: _updated after push_

### Verified only locally

The suite was run locally on Python 3.14. CI runs Python 3.12. Local and CI runs both passed on the commits above.

### Open items

F-05, F-18 and F-19 are extractor behaviour, reported only (see the eval). F-12 is mitigated, not fixed. Residual low-impact items are listed in `docs/FINDINGS.md`.

### How we used AI tools

We used AI coding tools (Claude Code) to analyse the starter and draft the plan. Separate implementer and reviewer agents did the work, and each change was reviewed by a separate reviewer agent or by the coordinating agent before it was pushed.

Independent checks:

- Probe scripts reproduced each defect against the running starter before any test was written.
- The main defects (F-01, F-02, F-04, F-07) were also reproduced in a real Chrome browser, driven by the AI assistant through the Claude in Chrome extension on the owner's machine, before and after the fixes.
- Owner's independent check: _to be confirmed by the owner_

One example of a review catching an AI mistake: the defect-capture script always recorded exit code 0, so a failing capture looked like a pass. The review found it and it was fixed in commit 8d2135f.

### Time and next check

Approximate active time: _to be confirmed by the owner_

Next check to add first: a CI assertion that no High-confidence wrong value appears in `events.onset_date` or `patient_age` (the release threshold in `reports/eval/SUMMARY.md`). See the gap in the risk map.
