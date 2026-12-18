# MiniCase test suite and defect fixes: design

Date: 2026-12-18 · Status: draft for approval

## 1. Intent

Deliver the TheraGenX SDET take-home (`MiniCase-SDET-Exercise.pdf`) on top of the supplied
MiniCase starter. MiniCase turns a free-text safety report into a structured case that a
reviewer edits in a browser. The graders want evidence that a passing build means saved
data is correct. The suite must catch real defects with real assertions; no test may be
bent to pass. The owner decided to **fix every defect outside the extractor**, not only the
single required one.

Scoring (100 points): browser workflow 20, API and storage 20, defect and fix 20,
extraction eval 15, CI and reproducibility 15, risk and coverage 10.

## 2. Goals, non-goals, anti-goals

**Goals**
- Playwright browser tests: a user action survives reload, reopen and an independent API read.
- API and storage tests: contract (status, content type, schema), catalog boundaries,
  roles, rejected-edit preservation, and stored SQLite values against a fresh API read.
- A regression test per defect that fails on the starter and passes after its fix, with
  captured before/after output. Defect F-02 gets the full write-up.
- An extraction eval: 10 reports × 3 runs through the real `POST /extract`, fair matching,
  per-field scores, a list of High-confidence errors, a stable CI gate.
- One command that starts an isolated service and runs every required check; GitHub
  Actions runs it on push and pull request and publishes evidence whether it passes or fails.
- A risk map and README that point at all the evidence.
- A backend coverage gate (owner's request): statement and branch coverage of
  `app/minicase/` measured on the running service; the pipeline fails below the threshold.

**Non-goals**
- Load testing, dashboards, visual screenshot comparison, new features (no points).
- Frontend JavaScript coverage (Playwright for Python has no built-in JS coverage; listed
  as an exclusion).

**Anti-goals (failure even if green)**
- Editing `catalog.json`, `openapi.yaml`, `documents/`, `expected/` or `app/minicase/extractor.py`.
- Tests that assert the buggy behaviour, accept a "Saved." banner as proof, or depend on
  another test's records.
- Sleeps, retries that hide the first failure, or `/test-api/reset` during the run.
- A broken evaluator or missed gate that still exits 0.

## 3. Constraints

- Python, pytest, Playwright for Python. CI pins Python 3.12 (the README's verified
  version). This machine has 3.14; local runs use a `.venv` on 3.14 and the README says so.
- Time cap: 5 active hours, recorded in the README.
- Git: baseline commit `0edc02f` is the untouched starter (PDF excluded via
  `.git/info/exclude`). Work happens on branch `work/test-suite`. Remote:
  `github.com/AyaElrhayour/QA_assessment` (public, the owner's decision).
- The contract governs HTTP behaviour, the catalog governs field rules, the labels govern
  the eval. Every ambiguity and the assumption tested go in `docs/FINDINGS.md`.

## 4. Approaches considered

**Service under test**
- *Chosen: pytest launches the app itself.* A session fixture starts
  `uvicorn minicase.main:app` as a subprocess on a free port with `MINICASE_DB` pointing to
  a fresh temp file, and stops it at the end. The same command works locally and in CI,
  tests can open the SQLite file read-only, and the suite can run against any commit
  (needed for before/after).
- *Rejected: docker-compose service.* Slower, the DB sits behind a volume, and running the
  suite against the baseline commit is awkward.

**Before/after evidence**
- *Chosen: tests first, then one fix per commit.* Commit 1 adds the whole suite on the
  untouched starter; every defect test carries a strict xfail marker naming its finding,
  so the build is green. `pytest --runxfail <test>` on that commit prints the real failing
  assertion (the "before"). Each fix commit removes one marker and fixes the code; the
  same test passes (the "after"). Strict mode means a fix that forgets its marker turns
  the build red (XPASS).
- *Rejected: alternating red/green commits.* Leaves red builds in history and does not
  show the brief's strict expected-failure handling.

## 5. Findings and fixes

IDs are stable and used in test markers, commit messages and docs. F-05, F-18 and F-19 are
extractor behaviour: reported in the eval and findings list, **never fixed**.

| ID | Finding (all reproduced on the starter) | Fix (focused) | Tier |
|---|---|---|---|
| F-01 | UI term input allows 500 characters; catalog `max_length` is 255 | `web/app.js` `maxlength="255"` | 1 |
| F-02 | Delete + edit in one save writes the edit to the wrong row (positional `zip`) | `_save_events` updates by `record_id` only | 1, headline |
| F-03 | Creating from an extraction stores the reporter **label**, not the ID; label beats value (value 2 + label "Lawyer" → 4); an unknown label is stored and read back as null | store `reporter_type` from `value`; validate it as a codelist ID | 1 |
| F-04 | A save that touches events drops `patient_age` but marks it "Reviewed" | one UPDATE that always writes `patient_age` | 1 |
| F-06 | `patient_age = 120` rejected (`>= max`); catalog says 0–120 inclusive | `> max` | 1 |
| F-07 | Reader token can PATCH a case | `patch_case` uses `require_reviewer` | 1 |
| F-08 | Concurrent creates return 500 (`COUNT(*)+1` IDs collide; 161/200 failed in a probe) | allocate the ID inside `BEGIN IMMEDIATE` from `MAX` of existing IDs, with a busy timeout | 1 (last) |
| F-09 | `POST /cases` validates nothing: future date, age 500, unknown reporter, non-date strings, bogus confidence all give 201 | validate supplied values against the catalog (null allowed for a draft); 422 and no case on failure | 1 (brief rule) |
| F-10 | Structurally invalid extraction (`events: ["x"]`) gives 500 `text/plain` | typed request models → 422 in the Errors shape | 1 |
| F-11 | UI turns `serious = null` into `false` when any other part of the row is edited | keep null unless the reviewer ticks or unticks; show it as undetermined | 2 |
| F-12 | Case list renders stored values via `innerHTML` (stored XSS through F-09) | build cells with `textContent` | 2 |
| F-13 | Create button: no error handling, double click creates two cases | disable while in flight; show the error | 2 |
| F-14 | Switching to Reader leaves the editor open with an active Save | close or reload the editor on role change | 2 |
| F-15 | Changing the receipt date does not re-check stored onset dates against the 10-year rule | validate stored events against the new receipt date | 2 |
| F-16 | `patient_age: true` accepted and stored as 1 | strict integers for age and reporter | 2 |
| F-17 | Unknown routes return `{"detail": ...}`, not the Errors shape | handler for Starlette HTTP errors | 2 |
| F-05 | Extractor reads `dd/mm` as `mm/dd` with High confidence (doc-05, doc-08 onsets) | not fixed (fixed baseline) | eval |
| F-18 | Extractor reads "8 months" as age 8, High (doc-09, expected 0) | not fixed | eval |
| F-19 | Extractor gives `serious` True or None at random for "hospitalised"/"admitted" (doc-03, doc-07) | not fixed; shown as run-to-run variance | eval |

Tier 1 is fixed in this order: F-07, F-06, F-04, F-02, F-03, F-09/F-10, F-01, F-08.
Tier 2 follows if time allows. Anything not reached keeps its strict xfail marker and is
listed in the README as open. Every fix commit message names its finding ID.

**Headline defect F-02** gets the full write-up in `docs/DEFECT-F-02.md`: expected vs
observed, impact (a reviewer's edit silently lands on a different adverse event, and the
event they edited keeps old data, while the UI says "Saved."), supporting requirement
(catalog: "Each row has a stable record_id"; contract: "rows not listed stay as they are";
brief: "identify events by their stored IDs"), the test command, the starter's failing
output, the commit IDs, and the passing output. A neighbouring test (delete only; edit
only; delete + add) shows what the fix preserves.

## 6. Test suite design

```
tests/
  conftest.py          service fixture, API clients, seed factory, read-only DB helper
  support/             launcher, OpenAPI validator, known_defect("F-xx") marker helper
  unit/                pure functions, in-process, no server (validation, catalog, cases helpers, eval scoring)
  integration/
    api/               contract, rules/boundaries, create-from-extraction, patch semantics
    storage/           SQLite read-only vs fresh API read; cases.py against a temp DB
  security/            auth (401), roles (403), stored-markup rendering
  e2e/                 Playwright reviewer workflow
  perf/                concurrency correctness and a latency smoke budget
eval/                  scoring.py, matching.py, run_eval.py (CLI)
reports/               eval runs and summaries, defect before/after output, coverage (committed)
docs/                  FINDINGS.md, DEFECT-F-02.md, RISK_MAP.md, this spec
scripts/run_checks.sh  the one command
.github/workflows/ci.yml
```

**Test levels** (each directory also gets a pytest marker of the same name, so
`pytest -m unit` etc. work; all levels are required gates).

| Level | Runs against | Purpose |
|---|---|---|
| unit | functions imported in-process | exact rule boundaries (`check_case`, `check_event`, `_minus_years`), reporter mapping, eval matching/scoring on synthetic fixtures; fast, no I/O |
| integration | running service + its SQLite file; `cases.py` with a temp DB connection | API behaviour, contract, stored values; F-02 and F-04 also asserted directly on `update_case` so the defect is caught below the HTTP layer |
| security | running service and browser | 401 for missing/invalid token, 403 for every reviewer-only operation as Reader, nothing changed after a denied write, stored markup renders as text (F-12) |
| e2e | Chromium via Playwright against the running service | the reviewer workflow UI-01..UI-08 |
| perf | running service, threads from the test | concurrency correctness: 20 concurrent creates and 20 concurrent edits on different cases all succeed with unique IDs and no lost writes (F-08); latency smoke: p95 of 100 sequential `GET /cases/{id}` under 500 ms (localhost is ~10 ms, so the margin keeps CI stable). No heavy load or soak tests (brief: no extra points). |
| regression | the tests above marked `known_defect("F-xx")` | one per finding; before/after evidence |
| eval | the real `POST /extract` | extractor quality over 3 runs (section 7) |

Out of scope, listed in the README as next checks: cross-browser runs, accessibility audit,
mutation testing.

**Isolation.** One service and one temp DB per pytest session. Every test creates its own
cases through `/test-api/seed` or the page and identifies them by the returned `case_id`
and `record_id`s, never by position or count. `/test-api/reset` is never called. Tests
that check "no case was created" compare `GET /cases` before and after; this relies on the
suite running serially, which the README states.

**Readiness without sleeps.** The launcher polls `/health` with a short request timeout and
a hard deadline, and fails with the server log if the deadline passes. Playwright waits on
conditions (`expect(...)`, `page.expect_response`), never on time.

**Contract checks.** Load `openapi.yaml` once and validate response bodies with an
OpenAPI 3.0 validator (handles `nullable` and `$ref`). Each contract test asserts status,
`Content-Type: application/json`, and the schema for that status. Covered: 200 GET case,
201 POST /cases, 200 PATCH, 422 invalid PATCH, 401, 403, 404.

**Catalog boundaries (API).**
- `patient_age`: 0 and 120 accepted, −1 and 121 rejected.
- `receipt_date`: today accepted, tomorrow rejected.
- `term`: 255 characters accepted, 256 rejected.
- `onset_date`: exactly receipt − 10 years accepted, one day earlier rejected.
- `reporter_type`: 1 and 5 accepted, 0 and 6 rejected.

Every rejection also asserts the stored case is unchanged (API read plus DB read).

**Roles.**
- Reader: GET cases, case and codelist succeed. PATCH, extract, create and seed give 403 and change nothing.
- No token or a wrong token: 401.

**Storage.** Open `file:<db>?mode=ro` with `uri=True`. After a saved change, compare
the stored row with a fresh GET:
- `patient_age` after a scalar edit;
- `reporter_type` stored as the codelist ID (F-03);
- events by `record_id` (`serious` as 0/1/NULL);
- confidence JSON.

**Browser workflow (Playwright, Chromium, headless).** Selectors: the existing
`data-testid`s, field ids, `aria-label`s and `tr[data-record-id]`.

- UI-01: paste `documents/doc-01.txt`, Extract, Create. Read the case ID. Reload, reopen,
  assert the shown values match the API read. The extractor shuffles event order, so
  match events by term and record_id.
- UI-02: seed a case with two events. Edit patient age, save, reload, reopen. Assert the
  shown age and the API age. Assert the untouched receipt date and both events (by
  record_id) are unchanged.
- UI-03: add an event, save, reload, reopen. The new record_id appears with its values;
  the siblings are unchanged.
- UI-04: delete one event and edit another in one save (F-02 at the UI level).
- UI-05: the term input's `maxlength` equals the catalog `max_length` (F-01).
- UI-06: a Reader cannot persist an edit (F-07/F-14).
- UI-07: a null `serious` stays null after a term-only edit (F-11).
- UI-08: a failed create shows an error and a double click creates one case (F-13).

Traces are kept on failure.

**Known-defect marker.** `known_defect("F-xx")` wraps
`pytest.mark.xfail(strict=True, reason="F-xx: <title> — docs/FINDINGS.md#f-xx")`. Regression
tests assert the correct behaviour only. No rerun or reorder plugins are installed.
On the tests-only commit, `pytest --runxfail <test id>` is captured for every Tier 1
finding into `reports/defects/F-xx-before.txt`; after its fix commit the same command is
captured into `F-xx-after.txt`.

**F-11 expected behaviour.** The backend requires `serious` on an edited event, so after
the fix a term-only edit of a null-serious row must not store `false`: the save is
rejected with a visible message until the reviewer decides, and the stored value stays
null. The test asserts the stored value is never silently `false`.

## 7. Extraction eval

- `eval/run_eval.py` starts its own service (same launcher), posts each of the 10 reports
  3 times to `POST /extract`, and keeps every raw response unchanged
  (`reports/eval/run-N/raw/doc-XX.json`).
- **Scalars.** Compare `receipt_date` as an ISO string, `reporter_type` by codelist ID
  (`value`, not label), and `patient_age` as an int. Compare types strictly, so
  `0 ≠ None ≠ False`.
- **Events.** Pair events one-to-one by normalized term: Unicode NFC, trim, collapse
  inner whitespace, casefold. Punctuation (parentheses, `&`, hyphens) is kept.
  Duplicates of one term on either side pair in document/label order, then by best field
  agreement. Any leftovers are unmatched.
- **Unmatched events.** In an unmatched label event, each non-null field counts as
  *missing*. In an unmatched predicted event, each non-null field counts as *extra*. A
  null on both sides counts as *both absent*, kept separately and left out of the score.
- **Outcomes per scalar and event field (`term`, `serious`, `onset_date`).** Each value is
  one of correct, wrong, missing, extra, or both-absent.
- **Score.** For each field and pooled, score = C / (C + W + M + E), shown as "N/A" when
  the denominator is 0.
- **High-confidence errors.** List every wrong or extra non-null prediction with
  confidence High: report, field, expected, actual.
- **Outputs.** A per-report scored JSON, a summary per run (JSON + Markdown), and
  `reports/eval/SUMMARY.md` with the observed min–max range per field and pooled, the
  proposed release threshold and its trade-off, and the High-error list.
- **CI gate, two parts.**
  1. Deterministic unit tests of matching and scoring on synthetic fixtures.
  2. A stable bound: the pooled score must be at least the worst case the supplied
     extractor can produce. Its only randomness is F-19 (each of the two affected
     `serious` values is True or None), so the worst case is computed exactly and
     documented.

  A crash, a missing report, or the pooled score falling below the bound exits nonzero.

## 8. Coverage gate

The launcher starts the service as `coverage run --branch --source=app/minicase -m uvicorn ...`
with `sigterm = true`, so data is written when the fixture stops the server. Both pytest
and the eval launch the service under coverage, and the unit tests run in-process under
`pytest-cov`; all data files are combined. Then
`coverage report --fail-under=N` and an HTML report go to `reports/coverage/`.
N is set after the first full measured run, a few points below the observed total
(expected around 90), and the README records the measured value, the threshold and any
exclusions (e.g. `__init__.py`, unreachable defensive lines marked `# pragma: no cover`
only with a stated reason). The README also states the limit: coverage shows which lines
ran, not that they were asserted (F-02's code was executed by passing delete-only tests
while the defect was live), so the risk map remains the primary evidence.

## 9. One command, CI, gates

- `scripts/run_checks.sh`:
  1. runs pytest (unit, integration, security, e2e, perf) with a JUnit XML report;
  2. runs the eval;
  3. combines coverage and applies the `--fail-under` gate;
  4. writes a short Markdown summary.

  The eval still runs when pytest fails, so evidence always exists. The script exits
  nonzero if either step fails.
- `.github/workflows/ci.yml`:
  - runs on push and pull_request;
  - uses Python 3.12 and installs test dependencies;
  - installs Chromium with `--with-deps`, then runs the script;
  - publishes the JUnit results, `reports/` and Playwright traces as artifacts with
    `if: always()`, and appends the summaries to `$GITHUB_STEP_SUMMARY`.
- README section "What makes each gate fail":
  - a failed assertion;
  - an XPASS on a strict known defect;
  - a service that never becomes healthy;
  - an evaluator crash or missing output;
  - the eval bound being missed;
  - backend coverage below the threshold.

## 10. Risk map and README

- `docs/RISK_MAP.md` maps the four highest risks to requirement, test IDs, test level, and
  observed result, with counts: how many are automated, how many passed. Proposed four:
  1. a saved edit corrupts or loses case data (F-02, F-04);
  2. an unauthorised write (F-07);
  3. invalid or mis-coded data enters storage at creation (F-09, F-03);
  4. High-confidence extractor errors reach a case unreviewed (F-05, F-18).

  It names the most consequential remaining gap, a plausible failure a green suite would
  miss, and the assertion to add.
- `README.md` keeps the starter's setup and adds:
  - prerequisites and the one command;
  - the gates;
  - links to the risk map, the F-02 evidence and all three eval summaries;
  - the findings list with status;
  - recorded assumptions;
  - how AI tools were used and one independent check;
  - approximate active time and the next check to add.

## 11. Recorded assumptions (to verify and log in FINDINGS.md)

- For an extraction's reporter type, `value` (the ID) wins over `label`. A non-null value
  must be a codelist ID. A label that disagrees with the value is ignored, not rejected.
- In a draft from `POST /cases`, any field may be null. A supplied value is checked with the
  same rules as PATCH and seed. The 10-year onset rule applies only when both dates are present.
- Partial event updates are not supported: an edited event row is sent whole (term and
  serious required), matching what the UI sends.
- "8 months" should be age 0 (from `expected/doc-09.json`), so the extractor's 8 is a wrong
  High prediction.

## 12. Left to the builder

- The exact coverage threshold, after the first measured run.
- Exact library for OpenAPI schema validation (for example `openapi-schema-validator`) and any
  extra test dependencies.
- Exact text of findings, the release threshold number (after seeing the three runs), and
  the chosen "most consequential gap".
- Whether Tier 2 fixes fit in the time cap.
