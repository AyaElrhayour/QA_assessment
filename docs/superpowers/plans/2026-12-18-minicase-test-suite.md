# MiniCase Test Suite and Defect Fixes Implementation Plan

> **Historical record.** This is the plan the work was executed from. Later reviews changed some details (for example, `_plain` and its unit test were removed, and the markup test was renamed). The current state is described in `README.md` and `docs/FINDINGS.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a multi-level test suite for the MiniCase starter. Every confirmed
defect is first caught by a strict-xfail test, then fixed in its own commit with
before/after evidence. Add an extraction eval, a coverage gate and CI.

**Architecture:**
- A shared launcher (`harness/service.py`) starts the real FastAPI app as a subprocess
  under coverage.py, on a free port, with a fresh SQLite file. pytest and the eval
  runner both use it.
- Tests are split by level: `unit`, `integration`, `security`, `e2e`, `perf`.
- Defect tests carry `known_defect("F-xx")`, which is strict xfail plus a `finding`
  marker. On the fix commit this becomes `fixed_defect("F-xx")`, which keeps the
  `finding` marker.
- `scripts/run_checks.sh` is the single command. It runs pytest, then the eval, then
  the coverage gate, and exits nonzero if any of them fails.

**Tech Stack:**
- Test tools: Python, pytest 8, pytest-playwright (Chromium), requests, PyYAML,
  openapi-schema-validator, coverage.py.
- CI: GitHub Actions.
- App under test: FastAPI 0.115.6 / uvicorn 0.34.0, unchanged.

**Spec:** `docs/superpowers/specs/2026-12-18-minicase-test-suite-design.md`

## Global Constraints

- Never edit `catalog.json`, `openapi.yaml`, `documents/`, `expected/`, `app/minicase/extractor.py`.
- Product fixes only in `app/` or `web/`, one finding per fix commit; commit message starts `fix(F-xx):`.
- No `time.sleep`, no retries/rerun plugins, never call `/test-api/reset` from tests.
- Every test creates its own records and identifies them by returned `case_id` / `record_id`, never by position or total count (exception: "no case created" checks compare `GET /cases` length before/after; the suite runs serially).
- Regression tests assert the correct behaviour only; known defects use `known_defect("F-xx")` (strict xfail).
- CI Python 3.12; local `.venv` may be 3.14 (README states this).
- Work on branch `work/test-suite`; do not push without asking the owner.
- Commits carry no Co-Authored-By or AI attribution line (owner rule, 2026-12-18).
- Default seed body (used everywhere a "valid case" is needed): `receipt_date "2025-01-10"`, `reporter_type 1`, `patient_age 40`, events `[{"term": "Headache", "serious": false, "onset_date": "2025-01-05"}, {"term": "Nausea", "serious": true, "onset_date": "2025-01-06"}]`.

## Review Focus

1. Clearing optional `patient_age` (PATCH `{"patient_age": null}`) must store NULL and leave the other fields untouched. Test: Task 4.
2. A draft created with `receipt_date: null` and an event onset, then completed by PATCH with a receipt more than 10 years after the onset, must be rejected (422) and nothing stored. Test: Task 6.
3. Deleting every event of a case must persist a case with zero events (`event_count` 0 in `GET /cases`). Test: Task 5.
4. Terms with meaningful punctuation or non-ASCII characters (`Rash (maculopapular) on arms & legs`, `Œdème du visage`) must round-trip byte-for-byte through the API and storage. Test: Task 5.
5. The 255 term limit counts characters, not bytes: 255 × `é` accepted, 256 rejected. Test: Task 4.

---

## File map

| Path | Responsibility |
|---|---|
| `requirements-dev.txt` | `-r app/requirements.txt` + pytest>=8, pytest-playwright>=0.5, requests>=2.32, pyyaml>=6, openapi-schema-validator>=0.6, coverage>=7.6 |
| `pyproject.toml` (modify) | same deps; `[tool.pytest.ini_options]` |
| `.coveragerc` | coverage config shared by pytest process and service subprocesses |
| `.gitignore` (modify) | add `.coverage*`, `reports/coverage/html/` |
| `harness/__init__.py`, `harness/service.py` | launch/stop the app; `Service` dataclass |
| `harness/summary.py` | builds `reports/RUN_SUMMARY.md` from JUnit XML, eval summary, coverage total |
| `tests/conftest.py` | fixtures, `--finding` option, directory → level marker |
| `tests/support/api.py` | `ApiClient`, `load_document`, `DEFAULT_SEED` |
| `tests/support/db.py` | read-only SQLite helpers |
| `tests/support/contract.py` | `assert_matches_contract` |
| `tests/support/defects.py` | `FINDINGS`, `known_defect`, `fixed_defect`, `defect_marks` |
| `tests/unit/…` | backend pure-function tests; eval matching/scoring tests |
| `tests/integration/api/…` | health, contract, catalog rules, patch semantics, create-from-extraction |
| `tests/integration/storage/…` | SQLite read-only vs API; `cases.py` against a temp DB |
| `tests/security/…` | auth, roles, markup |
| `tests/perf/…` | concurrency, latency |
| `tests/e2e/review_page.py`, `tests/e2e/test_*.py` | Playwright page object and workflow tests |
| `evaluation/__init__.py`, `normalize.py`, `matching.py`, `scoring.py`, `gate.py`, `run_eval.py` | extraction eval |
| `scripts/run_checks.sh`, `scripts/capture_defect.sh` | one command; before/after capture |
| `.github/workflows/ci.yml` | CI |
| `reports/` | eval runs, defect captures, coverage text report, run summary (committed) |
| `docs/FINDINGS.md`, `docs/DEFECT-F-02.md`, `docs/RISK_MAP.md`, `README.md` | evidence and handoff |

---

## Phase A: the suite, on the untouched starter (Tasks 1–13)

### Task 1: Tooling, launcher and fixtures

**Files:**
- Create: `requirements-dev.txt`, `.coveragerc`, `harness/__init__.py`, `harness/service.py`, `tests/conftest.py`, `tests/support/__init__.py`, `tests/support/api.py`, `tests/support/db.py`, `tests/support/contract.py`, `tests/support/defects.py`, `tests/integration/api/test_health.py`
- Modify: `pyproject.toml`, `.gitignore`
- Delete: `tests/.gitkeep`

**Interfaces:**
- Produces:
  - `harness.service.PROJECT_ROOT: Path`.
  - `harness.service.Service` is a dataclass with `base_url: str`, `db_path: Path`,
    `log_path: Path` and `process: subprocess.Popen`.
  - `harness.service.running_service(work_dir: Path, *, coverage: bool = True,
    startup_timeout: float = 30.0) -> ContextManager[Service]`.
  - `tests.support.api.ApiClient(base_url: str, token: str | None)` has
    `.get(path, **kw)`, `.post(path, json=None, **kw)` and `.patch(path, json=None, **kw)`,
    each returning a `requests.Response`, with a 10 s timeout.
  - `tests.support.api.REVIEWER_TOKEN = "reviewer-token-7f3a"` and
    `READER_TOKEN = "reader-token-2c9d"`.
  - `tests.support.api.DEFAULT_SEED: dict` (Global Constraints) and
    `load_document(name: str) -> str`, where `name` is like `"doc-01"`.
  - `tests.support.db`: `connect_ro(db_path) -> sqlite3.Connection`
    (`file:{path}?mode=ro`, `uri=True`, row_factory Row);
    `case_row(db_path, case_id) -> dict | None`;
    `event_rows(db_path, case_id) -> dict[int, dict]` keyed by `record_id`;
    `case_count(db_path) -> int`.
  - `tests.support.contract.assert_matches_contract(resp: requests.Response, path: str,
    method: str, status: int) -> None`.
  - `tests.support.defects`:
    - `FINDINGS: dict[str, str]` maps ID → title for F-01…F-19;
    - `known_defect(fid) -> decorator`;
    - `fixed_defect(fid) -> decorator`;
    - `defect_marks(fid, fixed: bool = False) -> list[MarkDecorator]`, for `pytest.param(..., marks=...)`.
  - Fixtures in `tests/conftest.py`:
    - `service` (session);
    - `base_url` (session, overrides pytest-base-url);
    - `reviewer`, `reader`, `anonymous` (session `ApiClient`s);
    - `db_path` (session);
    - `seed_case` (function) → callable `seed_case(**overrides) -> dict`, which POSTs
      `DEFAULT_SEED | overrides` to `/test-api/seed`, asserts 201 and returns the body;
    - `extract` (function) → callable `extract(doc: str) -> dict`, which POSTs the
      document text to `/extract` as reviewer, asserts 200 and returns the body.

- [ ] **Step 1: Dependencies and config**
  - Write `requirements-dev.txt` (see the file map).
  - Set `pyproject.toml` dependencies to the same list.
  - Set `[tool.pytest.ini_options]`:
    - `testpaths = ["tests"]`, `pythonpath = [".", "app"]`;
    - `addopts = "-ra --strict-markers"`;
    - `markers = ["unit", "integration", "security", "e2e", "perf", "finding(id): links a test to a finding in docs/FINDINGS.md"]`;
    - `xfail_strict = true`.
  - Write `.coveragerc`:
    - `[run]`: `branch = True`, `source = app/minicase`, `parallel = True`,
      `sigterm = True`, `data_file = reports/coverage/.coverage`;
    - `[report]`: `show_missing = True`, `skip_empty = True`, `fail_under = 0` (set in Task 27).
  - Append `.coverage*` and `reports/coverage/html/` to `.gitignore`.

- [ ] **Step 2: Create the venv and install**

Run:
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium
```
Expected: the install finishes with no errors.

- [ ] **Step 3: Write `tests/integration/api/test_health.py`**

```python
def test_health_is_public_and_ok(anonymous):
    r = anonymous.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

def test_service_uses_isolated_db(service):
    assert service.db_path.exists()
    assert PROJECT_ROOT not in service.db_path.parents  # never the starter's data/minicase.db
```

- [ ] **Step 4: Implement `running_service`**
  - **Command.** `[sys.executable, "-m", "coverage", "run", "--rcfile", ROOT/.coveragerc,
    "-m", "uvicorn", "minicase.main:app", "--app-dir", "app", "--host", "127.0.0.1",
    "--port", str(port)]`. When `coverage=False`, drop the coverage prefix. `cwd=PROJECT_ROOT`.
  - **Environment.** `MINICASE_DB=work_dir/"minicase.db"`. stdout and stderr go to
    `work_dir/"service.log"`.
  - **Port.** Bind a socket to port 0, read the port, close it.
  - **Readiness.** Loop until the deadline:
    1. If the process has exited, raise `RuntimeError` with the log tail.
    2. Try `requests.get(base_url + "/health", timeout=0.5)`, and on success yield.
    3. Otherwise pause with `process.wait(timeout=0.2)`, catching `TimeoutExpired`.
       This waits on the process, not a fixed sleep.

    When the deadline passes, raise with the log tail.
  - **Teardown.** `process.terminate()`, then `wait(10)`. If it doesn't stop, `kill()`.
    coverage's `sigterm=True` writes the data on SIGTERM.

- [ ] **Step 5: Implement the support modules and conftest**
  - **`--finding`.** `conftest.pytest_addoption` adds `--finding` (default None).
    `pytest_collection_modifyitems` does two things:
    1. Adds the level marker from the first directory under `tests/`
       (`unit|integration|security|e2e|perf`).
    2. When `--finding` is given, deselects items whose `finding` marker arg differs.
  - **`known_defect(fid)`.** Applies `pytest.mark.finding(fid)` and
    `pytest.mark.xfail(strict=True, reason=f"{fid}: {FINDINGS[fid]} (docs/FINDINGS.md#{fid.lower()})")`.
  - **`fixed_defect(fid)`.** Applies only `pytest.mark.finding(fid)`.
  - **`assert_matches_contract`.**
    1. Assert the status code, and that `Content-Type` starts with `application/json`.
    2. Load `openapi.yaml` once with `functools.cache`.
    3. Take the response object for `paths[path][method][str(status)]`, and follow a
       `$ref` into `components/responses` if there is one.
    4. Take `content["application/json"]["schema"]` and build
       `{**schema, "components": spec["components"]}`.
    5. Validate it with `openapi_schema_validator.validate(resp.json(), built, cls=OAS30Validator)`.

- [ ] **Step 6: Run**

Run: `pytest tests/integration/api/test_health.py -v`
Expected: 2 passed. Also check that `reports/coverage/.coverage.*` files appear after the run.

- [ ] **Step 7: Commit**

`git add -A && git commit -m "test: add service launcher, fixtures and contract helper"`

---

### Task 2: Backend unit tests

**Files:**
- Create: `tests/unit/test_validation.py`, `tests/unit/test_catalog.py`, `tests/unit/test_cases_helpers.py`

**Interfaces:**
- Consumes: `minicase.validation.check_case(receipt_date, reporter_type, patient_age)`,
  `check_event(index, term, serious, onset_date, receipt_date)`, `_minus_years(day, years)`;
  `minicase.catalog.id_for/label_for/codelist_ids`; `minicase.cases._reporter_id`, `_plain`;
  `known_defect`.

- [ ] **Step 1: Write the tests.** All dates are fixed past dates; `today` comes from `date.today()`.
  - **`test_validation.py`**:
    - `test_age_lower_boundary`: 0 → `[]`; −1 → error on field `patient_age`.
    - `test_age_upper_boundary_accepts_120`, with `@known_defect("F-06")`: 120 → `[]`.
    - `test_age_above_max_rejected`: 121 → one `patient_age` error.
    - `test_age_null_allowed`.
    - `test_receipt_today_ok_tomorrow_rejected`.
    - `test_receipt_and_reporter_required`: None → `"is required"` for both.
    - `test_reporter_codelist_bounds`: 1 and 5 ok; 0 and 6 → `"unknown codelist ID"`.
    - `test_term_length_boundary`: 255 → `[]`; 256 → `events[0].term` error.
    - `test_term_length_counts_characters`: `"é"*255` ok, `"é"*256` rejected (Review Focus 5).
    - `test_term_blank_rejected`: `"   "` → `"is required"`.
    - `test_serious_required`.
    - `test_onset_ten_year_boundary`: receipt 2025-01-10; onset 2015-01-10 ok; 2015-01-09 → `"must not be before 2015-01-10"`.
    - `test_minus_years_leap_day`: `_minus_years(date(2024,2,29), 10) == date(2014,2,28)`.
  - **`test_catalog.py`**:
    - `test_id_for_is_case_insensitive` (`"physician"` → 1);
    - `test_label_for_unknown_is_none`;
    - `test_codelist_ids` == `{1,2,3,4,5}`.
  - **`test_cases_helpers.py`**:
    - `test_reporter_id_digits` (`"3"` → 3);
    - `test_reporter_id_label_fallback` (`"Physician"` → 1);
    - `test_reporter_id_none`;
    - `test_plain_reporter_returns_codelist_id`, with `@known_defect("F-03")`:
      `_plain({"value": 2, "label": "Lawyer", "confidence": "High"}) == 2`.

- [ ] **Step 2: Run**

Run: `pytest tests/unit -v`
Expected: all pass, with 2 xfailed (F-06, F-03).

- [ ] **Step 3: Commit**

`git commit -m "test: add backend unit tests for catalog rules and helpers"`

---

### Task 3: Contract tests

**Files:** Create `tests/integration/api/test_contract.py`

**Interfaces:** Consumes `assert_matches_contract`, `seed_case`, `extract`, `reviewer`, `reader`, `anonymous`, `known_defect`.

- [ ] **Step 1: Write the tests.** Each test calls `assert_matches_contract(resp, <path>, <method>, <status>)`, then adds its own value assertions.
  - **Success responses:**
    - `test_get_case_200`: seed, then GET returns the seeded values.
    - `test_list_cases_200`: the seeded `case_id` is in the list, with `event_count == 2`.
    - `test_create_case_201_from_real_extraction`: from `extract("doc-01")`; `case_id`
      matches `^MC-\d{4}$`.
    - `test_patch_200`: `patient_age` 41.
    - `test_extract_200`.
    - `test_codelist_200`.
  - **Error responses:**
    - `test_patch_422_errors_shape`: age 500; `errors[0].field == "patient_age"`.
    - `test_get_unknown_case_404`.
    - `test_missing_token_401`: GET /cases with `anonymous`.
    - `test_reader_extract_403`.
    - `test_unknown_route_uses_errors_shape`, with `@known_defect("F-17")`: GET
      `/no-such-route` → 404 with a body `{"errors": [...]}`. Validate it against
      `components/schemas/Errors` directly, because the path is not in the contract.

- [ ] **Step 2: Run** `pytest tests/integration/api/test_contract.py -v`. Expected: pass, with 1 xfailed.
- [ ] **Step 3: Commit** `git commit -m "test: add OpenAPI contract tests"`

---

### Task 4: Catalog rules through the API, and rejected edits

**Files:** Create `tests/integration/api/test_catalog_rules.py`

**Interfaces:** Consumes `seed_case`, `reviewer`, `db_path`, `tests.support.db.case_row/event_rows`, `known_defect`, `defect_marks`.

- [ ] **Step 1: Write the tests**
  - **`test_patient_age_boundaries`.** Parametrized PATCH `patient_age`, with
    `(0, 200)`, `(-1, 422)`, `(121, 422)`, and
    `pytest.param(120, 200, marks=defect_marks("F-06"))`. A 200 asserts the API and DB
    hold the value. A 422 asserts the API and DB still hold 40.
  - **`test_receipt_date_boundaries`.** Today → 200; tomorrow → 422, with the stored
    value unchanged.
  - **`test_reporter_type_boundaries`.** 1 and 5 → 200; 0 and 6 → 422.
  - **`test_term_boundaries`.** Add an event: 255 × `"x"` → 200; 256 → 422 and the
    event count is unchanged. Also 255 × `"é"` → 200 and 256 → 422 (Review Focus 5).
  - **`test_onset_boundaries`.** Receipt 2025-01-10; adding an event with onset
    2015-01-10 → 200; 2015-01-09 → 422.
  - **`test_rejected_edit_preserves_saved_data`.**
    1. Save a valid change (age 41).
    2. Send `{"patient_age": 500, "reporter_type": 2}` → 422.
    3. Assert that the API and `case_row` still show age 41 and reporter `"1"`
       (stored text), and `updated_at` is unchanged.
  - **`test_clear_optional_age`** (Review Focus 1). `{"patient_age": null}` → 200;
    the DB `patient_age IS NULL`; receipt, reporter and events are unchanged.
  - **`test_strict_integer_types`.** Parametrized:
    `{"patient_age": true}`, `{"reporter_type": "2"}`, and an event with
    `{"serious": "yes"}`, each with `marks=defect_marks("F-16")` → 422 and nothing changed.

- [ ] **Step 2: Run.** Expected: pass, with xfailed for F-06 and F-16 (3 params).
- [ ] **Step 3: Commit** `git commit -m "test: add catalog boundary and rejected-edit API tests"`

---

### Task 5: Event patch semantics (API) and `cases.py` against a temp DB

**Files:** Create `tests/integration/api/test_patch_events.py`, `tests/integration/storage/test_cases_module.py`

**Interfaces:** Consumes `seed_case`, `reviewer`, `db_path`, `event_rows`, `known_defect`. The module tests use `minicase.db.SCHEMA`, `minicase.cases.seed_case/update_case/get_case` and `minicase.models.SeedCase/CasePatch/EventIn`, with `sqlite3.connect(tmp_path/"t.db")`, `row_factory = sqlite3.Row`, `executescript(SCHEMA)`.

- [ ] **Step 1: Write the API tests.** Seed three events: A (Headache), B (Nausea),
  C (`"Rash"`, `serious` false). Every test asserts on the API **and** on
  `event_rows(db_path, case_id)`, keyed by `record_id`.
  - **Pass on the starter:**
    - `test_edit_only_changes_that_row`: edit C → A and B are unchanged.
    - `test_delete_only`: delete B → A and C are unchanged, and B is gone.
    - `test_add_only`: the new `record_id` is not among A, B, C; the siblings are unchanged.
    - `test_delete_and_add`.
    - `test_delete_all_events` (Review Focus 3): `event_count == 0` in `GET /cases`.
    - `test_unknown_record_id_rejected`: 422, nothing changed.
    - `test_record_id_of_other_case_rejected`: 422, both cases are unchanged.
    - `test_punctuation_and_unicode_terms_round_trip` (Review Focus 4): add
      `Rash (maculopapular) on arms & legs` and `Œdème du visage`; the API and DB are
      identical to what was sent.
  - **`test_delete_and_edit_keeps_rows_by_id`**, with `@known_defect("F-02")`:
    1. Delete B and edit C to `"Rash, generalised"` / `serious` true.
    2. Assert C has the new values, A is exactly as seeded, and B is gone.
  - **`test_age_saved_with_event_change`**, with `@known_defect("F-04")`: send
    `{"patient_age": 77, "events": [new event]}` → API and DB age is 77.

- [ ] **Step 2: Write the module tests.** These go in `test_cases_module.py`, with the
  same scenarios as F-02 and F-04 but calling `update_case` directly, plus one passing
  control test (`test_module_edit_only`). Markers: `known_defect("F-02")` and `known_defect("F-04")`.
- [ ] **Step 3: Run.** Expected: pass, with 4 xfailed.
- [ ] **Step 4: Commit** `git commit -m "test: add event patch semantics at API and module level"`

---

### Task 6: Create from extraction, and storage checks

**Files:** Create `tests/integration/api/test_create_case.py`, `tests/integration/storage/test_sqlite_readonly.py`

**Interfaces:** Consumes `extract`, `reviewer`, `db_path`, `case_row`, `event_rows`, `case_count`, `known_defect`, `defect_marks`. The local helper `extraction(**fields) -> dict` builds a contract-shaped extraction. Its defaults are every scalar `{"value": None, "confidence": "Low"}`, reporter `{"value": None, "label": None, "confidence": "Low"}`, and `events []`.

- [ ] **Step 1: Write `test_create_case.py`**
  - **`test_draft_with_nulls_is_created`.** 201. Every scalar is null.
  - **`test_reviewer_completes_missing_required_values`.**
    1. Create a draft.
    2. PATCH `receipt_date` and `reporter_type` → 200.
    3. GET shows both values, and confidence is `Reviewed`.
  - **`test_invalid_supplied_value_rejected_and_no_case_created`.** Parametrized with
    `marks=defect_marks("F-09")`:
    - receipt `"2999-01-01"`;
    - age 121;
    - reporter value 6;
    - event term of 256 characters;
    - receipt `"<img src=x>"`;
    - age `"fifty"`;
    - confidence `"Bogus"`.

    Each one asserts 422, the contract `Invalid` shape, and that `case_count(db_path)` is unchanged.
  - **`test_malformed_extraction_is_422_json`.** Parametrized with
    `marks=defect_marks("F-10")`:
    - `{"fields": {"events": ["x"]}}`;
    - `{"fields": {"receipt_date": "2025-01-10", ...}}` (a string, not an object);
    - fields missing `patient_age`.

    Each one asserts 422, `application/json`, and the `Errors` schema.
  - **`test_draft_onset_checked_when_receipt_completed`** (Review Focus 2).
    1. Create a draft with receipt null, reporter value 1 and age 40, and an event with
       onset 2010-01-01 and `serious` false. The reporter must be supplied, otherwise the
       PATCH below fails for "reporter_type is required" and the test passes on the
       starter for the wrong reason.
    2. PATCH receipt 2025-01-10 → 422, and the error `field == "receipt_date"`.
    3. The DB receipt is still NULL.

    Mark it `@known_defect("F-15")`.
  - **`test_reporter_value_wins_over_label`.** Reporter `{"value": 2, "label": "Lawyer"}`
    → API `reporter_type == 2`. Mark it `@known_defect("F-03")`.
- [ ] **Step 2: Write `test_sqlite_readonly.py`**
  - **`test_readonly_connection_cannot_write`.** An `INSERT` through `connect_ro`
    raises `sqlite3.OperationalError`.
  - **`test_saved_age_matches_db_and_fresh_api`.** PATCH age 63. Assert DB
    `patient_age == 63 == GET["patient_age"]`, and DB `updated_at == GET["updated_at"]`.
  - **`test_events_stored_by_record_id`.** For every event, the DB `serious` value
    (0/1) matches the API bool, and the DB term and onset match the API.
  - **`test_extracted_case_stores_reporter_id`**, with `@known_defect("F-03")`: create
    from `extract("doc-01")` → the DB `reporter_type == "1"` and the API returns 1.
- [ ] **Step 3: Run.** Expected: the unmarked tests pass; F-09, F-10, F-15 and F-03 are xfailed.
- [ ] **Step 4: Commit** `git commit -m "test: add create-from-extraction and read-only SQLite checks"`

---

### Task 7: Security tests

**Files:** Create `tests/security/test_auth.py`, `tests/security/test_roles.py`, `tests/security/test_markup.py`

**Interfaces:** Consumes the clients, `seed_case`, `db_path`, `case_row`, `known_defect`, `defect_marks`, the `page` fixture and `base_url`.

- [ ] **Step 1: Write the tests**
  - **`test_auth.py`** is parametrized over every protected operation: GET /cases,
    GET /cases/{id}, PATCH /cases/{id}, POST /cases, POST /extract,
    GET /codelists/reporter_types and POST /test-api/seed. It runs each with no header,
    with `Token reviewer-token-7f3a`, and with `Bearer wrong`. Each is 401 with the
    `Errors` shape.
  - **`test_roles.py`**:
    - `test_reader_can_read`: GET list, case and codelist → 200.
    - `test_reader_denied_writes`, parametrized:
      - POST /extract, POST /cases and POST /test-api/seed → 403, and the case count is unchanged;
      - PATCH, with `marks=defect_marks("F-07")` → 403, and the DB row is unchanged.

    POST `/test-api/reset` is never sent, not even as a Reader, because the brief bans
    shared resets. The README records this.
  - **`test_markup.py`** (`test_stored_markup_never_executes`, with `@known_defect("F-09")`):
    1. POST /cases with receipt value `"<img src=x onerror=\"window.__xss=1\">"`.
    2. If the response is 201, open the page, wait for the case-list row
       `tr[data-case-id=<id>]` to be visible, and assert `page.evaluate("window.__xss")`
       is None and the row has no `img` element.
    3. Either way, assert the response was 422.

    This covers F-12, which is mitigated by the F-09 fix (see FINDINGS).
- [ ] **Step 2: Run.** Expected: pass, with xfailed for F-07 and F-09.
- [ ] **Step 3: Commit** `git commit -m "test: add authentication, role and stored-markup security tests"`

---

### Task 8: Performance tests

**Files:** Create `tests/perf/test_concurrency.py`, `tests/perf/test_latency.py`

- [ ] **Step 1: Write the tests.** Use `concurrent.futures.ThreadPoolExecutor(max_workers=20)` and `requests` directly.
  - **`test_concurrent_creates_all_succeed`** (`@known_defect("F-08")`).
    1. Send 20 concurrent seeds and 20 concurrent `POST /cases` from one `extract("doc-01")` result.
    2. All 40 return 201, with 40 distinct `case_id`s.
    3. `case_count` grew by exactly 40.
  - **`test_concurrent_edits_on_different_cases`.**
    1. Seed 20 cases one after another.
    2. PATCH them concurrently, with `patient_age = 50 + i`.
    3. All return 200, and each DB row holds its own value.
    4. This passes on the starter. It shows edits aren't lost under concurrency.
  - **`test_read_latency_budget`.** 100 sequential `GET /cases/{id}`; p95 (from
    `statistics.quantiles(n=20)[18]`) is under 0.5 s. The assertion message gives p50
    and p95. A comment explains the margin (localhost is about 10 ms).
- [ ] **Step 2: Run.** Expected: 2 passed, 1 xfailed.
- [ ] **Step 3: Commit** `git commit -m "test: add concurrency correctness and latency smoke tests"`

---

### Task 9: Playwright page object and reviewer workflow (UI-01 to UI-04)

**Files:** Create `tests/e2e/review_page.py`, `tests/e2e/test_review_workflow.py`

**Interfaces:**
- Produces `ReviewPage(page: Page)`, with these methods:
  - `goto()`: open `/`.
  - `select_role(label: str)`: `"Reviewer"` or `"Reader"`.
  - `create_from_report(text: str) -> str`: fill `#report-text`, click Extract, wait
    for `#create-btn` to be enabled, click it, wait for `#case-id` to be non-empty,
    and return its text.
  - `open_case(case_id: str)`: click `tr[data-case-id]`, then
    `expect(#case-id).to_have_text(case_id)`.
  - `reload_and_open(case_id: str)`.
  - `scalars() -> dict`: input values for `receipt_date`, `reporter_type` and `patient_age`, as strings.
  - `events() -> dict[int, dict]`: from `#events tbody tr[data-record-id]`, mapping
    each record ID to `{term, serious: bool, onset_date}`.
  - `set_patient_age(value: str)`.
  - `add_event(term: str, serious: bool, onset: str | None)`: fills the last row.
  - `edit_event(record_id: int, *, term=None, serious=None)`.
  - `delete_event(record_id: int)`.
  - `save() -> int`: `page.expect_response` on PATCH `/cases/`, click Save, return the status.
  - `message() -> Locator`.

- [ ] **Step 1: Write the tests.** None of them uses the "Saved." text as proof; each
  ends with `reload_and_open`, then the UI assertions, the API GET and the sibling
  checks by `record_id`.
  - **UI-01, `test_create_case_from_report`.** Run `create_from_report(load_document("doc-01"))`.
    After a reload, the UI scalars are `2026-03-14`, reporter `"1"` and age `"54"`. The
    events, matched by term, are Severe headache and Blurred vision, with their onset
    dates. The API GET is equal, and the UI `record_id`s are the API `record_id`s.
  - **UI-02, `test_edit_scalar_survives_reload`.** Seed a case, set the age to 61 and
    save (200). After a reload, the UI age is `"61"` and the API age is 61. The receipt
    date and both events (by `record_id`) are unchanged in the UI and the API.
  - **UI-03, `test_add_event_survives_reload`.** Add `"Dizziness"`, serious, onset
    2025-01-08. After a reload there's exactly one new `record_id` holding those values,
    and the siblings are unchanged.
  - **UI-04, `test_delete_and_edit_in_one_save`** (`@known_defect("F-02")`). Seed three
    events, delete B, edit C's term, and save. After a reload: C has the new term, A is
    unchanged, and B is gone, in both the UI and the API.
- [ ] **Step 2: Run** `pytest tests/e2e/test_review_workflow.py -v --tracing retain-on-failure --output test-results/playwright`. Expected: 3 passed, 1 xfailed.
- [ ] **Step 3: Commit** `git commit -m "test: add Playwright reviewer workflow tests"`

---

### Task 10: Playwright defect tests (UI-05 to UI-08)

**Files:** Create `tests/e2e/test_ui_defects.py`

- [ ] **Step 1: Write the tests**
  - **UI-05, `test_term_input_limit_matches_catalog`** (`@known_defect("F-01")`). After
    "Add event", the term input's `maxlength` attribute equals
    `catalog["fields"]["events"]["items"]["term"]["rules"]["max_length"]` (read from
    `catalog.json`).
  - **UI-06a, `test_reader_cannot_persist_edit`** (`@known_defect("F-07")`).
    1. Seed a case.
    2. `select_role("Reader")`, open the case, set the age to 99, save.
    3. The status is 403 and the message contains `"Save failed"`.
    4. The API age is still 40.
  - **UI-06b, `test_role_switch_closes_editor`** (`@known_defect("F-14")`). Open a case
    as Reviewer, then `select_role("Reader")` → `#editor` is hidden.
  - **UI-07, `test_unknown_serious_not_saved_as_false`** (`@known_defect("F-11")`).
    1. Create through the API (POST /cases) an event with `serious` null.
    2. In the UI, edit only its term, then save.
    3. Assert the API `serious` is not `False`, so it stays None.
    4. If the save was rejected, assert the message mentions `serious`.
  - **UI-08a, `test_failed_create_shows_error`** (`@known_defect("F-13")`).
    1. Extract `doc-01` as Reviewer, then `select_role("Reader")`.
    2. Click Create.
    3. `#extract-result` contains `"failed"`.
  - **UI-08b, `test_double_click_creates_one_case`** (`@known_defect("F-13")`).
    1. Extract `doc-01`, then `dblclick` `#create-btn`.
    2. Wait for `#case-id` to be non-empty.
    3. `GET /cases` grows by exactly 1.
- [ ] **Step 2: Run.** Expected: 6 xfailed.
- [ ] **Step 3: Commit** `git commit -m "test: add Playwright tests for UI defects"`

---

### Task 11: Eval matching and scoring (with unit tests)

**Files:** Create `evaluation/__init__.py`, `evaluation/normalize.py`, `evaluation/matching.py`, `evaluation/scoring.py`, `tests/unit/test_eval_matching.py`, `tests/unit/test_eval_scoring.py`

**Interfaces:**
- Produces:
  - `normalize_term(term: str | None) -> str | None`: NFC, strip, collapse whitespace,
    casefold; punctuation is kept.
  - `pair_events(expected: list[dict], predicted: list[dict]) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]`,
    returning `(pairs, unmatched_expected, unmatched_predicted)`. `expected` items are
    label events (plain values). `predicted` items are extractor events (`{"value", "confidence"}` per field).
  - `OUTCOMES = ("correct", "wrong", "missing", "extra", "both_absent")`.
  - `compare(expected, actual) -> str`: values are equal only if
    `type(e) is type(a) and e == a`. Otherwise: both None → `both_absent`; only
    expected → `missing`; only actual → `extra`; else `wrong`.
  - `score_report(label: dict, extraction: dict, report: str) -> list[dict]`. Each
    record is `{report, field, event_term, expected, actual, confidence, outcome}`.
    Field names are `receipt_date`, `reporter_type`, `patient_age`, `events.term`,
    `events.serious` and `events.onset_date`. Reporter compares `value` only.
  - `summarize(records: list[dict]) -> dict`, shaped as
    `{"fields": {field: {counts..., "score": float | None}}, "pooled": {...}}`.
    The score is C/(C+W+M+E), or None when the denominator is 0.
  - `format_score(score: float | None) -> str`: `"N/A"` or `"0.942"`.
  - `high_confidence_errors(records) -> list[dict]`: outcome in {wrong, extra},
    actual not None, confidence `"High"`.
- **Pairing algorithm.**
  1. Group both sides by normalized term.
  2. Within a group, pair in order: label order on the expected side, and predicted
     events sorted by `(onset value or "", serious value)` on the other.
  3. Extras on either side are unmatched.
- **Pairs.** A paired event's term is `correct`, because pairing guarantees equal
  normalized terms. Term variants show up as one missing plus one extra.
- **Unmatched events.** For an unmatched expected event, each non-null field is
  `missing` and each null field is `both_absent`. For an unmatched predicted event, each
  non-null field is `extra` and each null field is `both_absent`.

- [ ] **Step 1: Write the failing unit tests, all with synthetic data.**
  - `test_normalize_keeps_punctuation`: `"  Rash (maculopapular)  on arms & legs "` →
    `"rash (maculopapular) on arms & legs"`.
  - `test_pairing_ignores_order`.
  - `test_pairing_duplicates_one_to_one`: two "Fever" labels against three predictions
    → 2 pairs and 1 unmatched predicted.
  - `test_compare_distinguishes_false_zero_none`:
    `compare(False, 0) == "wrong"`, `compare(0, None) == "missing"`,
    `compare(None, False) == "extra"`, `compare(None, None) == "both_absent"`.
  - `test_unmatched_counts`.
  - `test_score_na_for_empty_denominator`: `format_score(None) == "N/A"`.
  - `test_pooled_score`: counts C=8, W=1, M=1, E=0 → 0.8.
  - `test_high_confidence_errors_lists_only_high_wrong_or_extra`.
- [ ] **Step 2: Run** `pytest tests/unit/test_eval_*.py -v`. Expected: FAIL with ImportError.
- [ ] **Step 3: Implement the modules.**
- [ ] **Step 4: Run.** Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat(eval): add term matching and field scoring with unit tests"`

---

### Task 12: Eval runner, gate and reports

**Files:** Create `evaluation/gate.py`, `evaluation/run_eval.py`, `tests/unit/test_eval_gate.py`

**Interfaces:**
- Produces:
  - `evaluation.gate.POOLED_FLOOR = 81 / 86`.
  - `check_gate(run_summaries: list[dict], expected_reports: int = 10) -> list[str]`
    returns failure messages, empty when the gate passes.
  - CLI: `python -m evaluation.run_eval --runs 3 --out reports/eval [--base-url URL]`.
    Without `--base-url` it uses `running_service(tmp, coverage=True)`. Exit code 0 or 1.
- **Floor derivation.** Write this in `gate.py` and in `SUMMARY.md`:
  - There are 87 label values. doc-04 age is null on both sides, so it counts as both
    absent, which leaves 86 scored values.
  - Deterministic errors: doc-05 onset, doc-08 onset and doc-09 age, all wrong.
  - Random: doc-03 and doc-07 `serious` is True (correct) or None (missing).
  - So the pooled score is in [81/86, 83/86].
  - Verify this with the three real runs. If any run falls outside that range, stop
    and report it rather than changing the floor.

- [ ] **Step 1: Write `test_eval_gate.py`**
  - Run summaries at floor pass.
  - Run summaries below floor fail.
  - Fewer than 10 reports fail.
  - Gate messages name the failing run.
- [ ] **Step 2: Implement `check_gate` and `run_eval`.** For each run n = 1..3:
  1. For each doc, POST `/extract` with the document text.
  2. Write the raw response unchanged to `run-n/raw/doc-XX.json`.
  3. Score it against `expected/doc-XX.json` and write `run-n/scored/doc-XX.json`.
  4. Write `run-n/summary.json` and `summary.md`: a per-field table (C, W, M, E, both
     absent, score), the pooled score, and the High-confidence error table (report,
     field, expected, actual).

  Then write `SUMMARY.md`:
  - the per-field and pooled min–max across runs;
  - the High-error list with how many runs each error appeared in;
  - the floor derivation;
  - a "Release threshold" placeholder heading that Task 27 fills in.

  If any exception, missing report or gate failure occurs, print it and exit 1.
- [ ] **Step 3: Run** `python -m evaluation.run_eval --runs 3 --out reports/eval`.
  Expected: exit 0, pooled values inside [0.942, 0.965], and the High errors are exactly
  doc-05 onset, doc-08 onset and doc-09 age.
- [ ] **Step 4: Commit,** including `reports/eval/`: `git commit -m "feat(eval): add 3-run extraction eval with stable gate and reports"`

---

### Task 13: One command, run summary, CI

**Files:** Create `scripts/run_checks.sh`, `scripts/capture_defect.sh`, `harness/summary.py`, `.github/workflows/ci.yml`

**Interfaces:**
- `scripts/run_checks.sh` takes no arguments and runs from the repo root:
  1. Remove the old `reports/coverage/.coverage*` and `test-results/`.
  2. `python -m coverage run --rcfile=.coveragerc -m pytest --junitxml=test-results/junit.xml --tracing retain-on-failure --output test-results/playwright`.
     On failure set `rc=1`.
  3. `python -m evaluation.run_eval --runs 3 --out reports/eval`. On failure set `rc=1`.
  4. `python -m coverage combine --rcfile=.coveragerc`, then
     `python -m coverage report --rcfile=.coveragerc | tee reports/coverage/report.txt`
     and `coverage html -d reports/coverage/html`. A failing report sets `rc=1`.
  5. `python -m harness.summary > reports/RUN_SUMMARY.md`.
  6. `exit $rc`.

  The script uses `set -u` but not `-e`, so every step runs and its evidence is produced.
- `scripts/capture_defect.sh <F-ID> <before|after>` writes the commit SHA and the exact
  command, then runs `python -m pytest --runxfail --finding <F-ID> -p no:cacheprovider -rA -v`
  and writes its output to `reports/defects/<F-ID>-<phase>.txt`. It always exits 0.
- `harness.summary.main()` prints Markdown:
  - pytest totals from the JUnit XML (tests, failures, errors, skipped, xfailed);
  - the pooled eval score per run from `reports/eval/run-*/summary.json`;
  - the coverage total from `reports/coverage/report.txt`.
- **CI** (`ci.yml`):
  - Runs on `push` and `pull_request`, on ubuntu-latest.
  - Steps: `actions/setup-python@v5` (3.12, pip cache), then
    `pip install -r requirements-dev.txt`, then
    `python -m playwright install --with-deps chromium`, then
    `bash scripts/run_checks.sh`.
  - With `if: always()`: `cat reports/RUN_SUMMARY.md reports/eval/SUMMARY.md >> $GITHUB_STEP_SUMMARY`,
    and `actions/upload-artifact@v4` named `evidence` with `test-results/`, `reports/`
    and `if-no-files-found: warn`.

- [ ] **Step 1: Write the scripts and the workflow.**
- [ ] **Step 2: Run** `bash scripts/run_checks.sh; echo "exit=$?"`. Expected: `exit=0`.
  The summary shows 0 failures and the xfailed count equals the number of known-defect
  tests. The coverage report exists.
- [ ] **Step 3: Prove the gate fails red.** Temporarily add `assert False` to a copy of
  `test_health`, run the script, and check that the exit is nonzero. Revert the change.
  Do the same with `POOLED_FLOOR = 1.0`. Note both results for the README.
- [ ] **Step 4: Commit** `git commit -m "ci: add one-command checks, run summary and GitHub Actions workflow"`.
  **This commit is the "tests-only on the starter" reference.** Record its SHA.

### Task 14: Capture the "before" evidence

- [ ] **Step 1:** For each of F-01, F-02, F-03, F-04, F-06, F-07, F-08, F-09, F-10,
  F-11, F-13, F-14, F-15, F-16 and F-17, run `scripts/capture_defect.sh <id> before`.
  Each file must show at least one FAILED test with the assertion. If any shows only
  passes, the test is wrong: stop and fix the test.
- [ ] **Step 2: Commit** `git add reports/defects && git commit -m "docs: capture failing regression output on the starter"`

---

## Phase B: fixes, one finding per task (Tasks 15–26)

**Every fix task follows these steps** (they are not repeated per task):
1. Replace that finding's `known_defect`/`defect_marks` uses with
   `fixed_defect`/`defect_marks(id, fixed=True)`. Run
   `pytest --finding <id>` and expect it to FAIL with the same assertion as the
   before capture.
2. Make the fix described below, and nothing else.
3. Run `pytest --finding <id> -v`. Expected: all pass.
4. Run `scripts/capture_defect.sh <id> after`.
5. Run the full `pytest`. Expected: 0 failed, 0 XPASS. An XPASS means the fix also
   fixed another finding: flip that one too and say so in the commit.
6. Commit with the message `fix(<id>): <title>`.

### Task 15: F-07 Reader can save
`app/minicase/main.py` `patch_case`: change the dependency to `require_reviewer`.

### Task 16: F-06 Age 120 rejected
`app/minicase/validation.py` `check_case`: change the upper check to `patient_age > rules["max"]`.

### Task 17: F-04 Age dropped when events change
`app/minicase/cases.py` `update_case`: write one `UPDATE` that always sets
`receipt_date`, `reporter_type`, `patient_age`, `confidence` and `updated_at`. Call
`_save_events` when `patch.events is not None or patch.deleted_record_ids`.

### Task 18: F-02 Delete plus edit changes the wrong row (headline)
`cases.py` `_save_events`: remove the `if deleted:` / `zip` branch. Always update each
event by its own `ev.record_id`, then delete `deleted`, then insert the new ones.

**Extra step:** write `docs/DEFECT-F-02.md` with these sections:
- expected behaviour;
- observed behaviour (the starter output from `reports/defects/F-02-before.txt`);
- impact;
- requirement and fixture sources (catalog "stable record_id", contract "rows not
  listed stay as they are", brief "identify events by their stored IDs");
- the test IDs: API, module and UI-04;
- the neighbouring tests that show what is preserved: edit-only, delete-only,
  delete-and-add;
- the command `pytest --runxfail --finding F-02` (before) / `pytest --finding F-02` (after);
- the before and after SHAs;
- links to both capture files.

### Task 19: F-03 Label stored instead of ID
`cases.py`:
- `_plain(field)` returns `field.get("value")`.
- `create_from_extraction` stores `None if value is None else str(value)` for `reporter_type`.
- Keep `_reporter_id`'s label fallback, so rows created by the starter still read correctly.

### Task 20: F-09 and F-10 Create from extraction validates nothing, and malformed input crashes
- **`models.py`.** Add these models:
  - `ExtractedDate(value: date | None, confidence: Confidence)`
  - `ExtractedInt(value: StrictInt | None, confidence)`
  - `ExtractedText(value: str | None, confidence)`
  - `ExtractedBool(value: StrictBool | None, confidence)`
  - `ExtractedCoded(value: StrictInt | None, label: str | None, confidence)`
  - `ExtractedEvent(term: ExtractedText, serious: ExtractedBool, onset_date: ExtractedDate)`
  - `ExtractionFields(receipt_date: ExtractedDate, reporter_type: ExtractedCoded, patient_age: ExtractedInt, events: list[ExtractedEvent])`
  - `Extraction(fields: ExtractionFields)`

  `Confidence = Literal["High", "Low", "Reviewed"] | None`. Every field has no default,
  so it is required (the contract `required` lists). Change
  `CreateCaseRequest.extraction` to `Extraction`.
- **`validation.py`.** Add the keyword-only parameter `draft: bool = False` to
  `check_case` and `check_event`. With `draft=True`, None is accepted for `receipt_date`,
  `reporter_type`, `term` and `serious`. Supplied values still face every rule.
- **`cases.create_from_extraction(conn, extraction: Extraction)`.** Validate with
  `draft=True` and raise `FieldErrors` before any insert. Field names are the same as for
  PATCH (`receipt_date`, `events[0].term`).
- **XPASS.** The Task 7 markup test (F-09) passes here. F-12 is recorded as mitigated by
  F-09 in FINDINGS.

### Task 21: F-15 Stored onset dates not rechecked when the receipt date changes
`cases.update_case`: when `receipt_date` is in the patch, check every stored event that is
neither replaced in `patch.events` nor in `deleted_record_ids` with
`check_event(..., receipt)`. Report each failure as
`{"field": "receipt_date", "message": f"would make onset_date of event {record_id} earlier than {earliest}"}`.

### Task 22: F-16 Non-integer types accepted
`models.py`: in `SeedCase` and `CasePatch`, `reporter_type` and `patient_age` become
`StrictInt | None`. In `EventIn`, `serious` becomes `StrictBool | None`.

### Task 23: F-17 Unknown routes ignore the contract error shape
`main.py`: add `@app.exception_handler(StarletteHTTPException)`. It returns
`{"errors": [{"field": None, "message": str(exc.detail)}]}` with `exc.status_code` and
keeps `exc.headers`.

### Task 24: F-01 UI term limit
`web/app.js` `eventRow`: change `maxlength="500"` to `maxlength="255"`.

### Task 25: F-13, F-14 and F-11 UI fixes (one commit each)
- **F-13.** In the create handler: disable `#create-btn` before the request; wrap it in
  `try/catch`; on error set `#extract-result` to `Create failed: <message>` and re-enable
  the button.
- **F-14.** In the role `change` handler: set `state.caseData = null`, hide `#editor`,
  show `#editor-empty`, clear the message, then `loadCases()`.
- **F-11.**
  - `eventRow`: when `ev.serious === null`, set `checkbox.indeterminate = true`.
  - `readRow`: send `serious: checkbox.indeterminate ? null : checkbox.checked`.
  - The `changedPayload` comparison becomes `row.serious !== saved.serious`.

  The backend then rejects the undecided row with `events[i].serious: is required`, and
  the UI shows that message.

### Task 26: F-08 Concurrent creates collide (last)
- `db.connect`: `sqlite3.connect(path, timeout=30)`.
- `_insert_case`: execute `BEGIN IMMEDIATE` before reading the next ID.
- `_next_case_id`: `SELECT COALESCE(MAX(CAST(substr(case_id, 4) AS INTEGER)), 0) + 1 FROM cases`,
  formatted `MC-{n:04d}`.
- Callers keep using `with db.connect() as conn`, which commits or rolls back.

**Extra verification:** run `pytest tests/perf -v` three times in a row. Every run passes.

---

## Phase C: gate, evidence and handoff

### Task 27: Coverage threshold, final run, documentation

**Files:** Modify `.coveragerc`, `evaluation/run_eval.py` (only the threshold text), `README.md`. Create `docs/FINDINGS.md`, `docs/RISK_MAP.md`. Commit `reports/`.

- [ ] **Step 1:** Run `bash scripts/run_checks.sh` and read the coverage total `T`. Set
  `fail_under = floor(T) - 3` in `.coveragerc`. Run the script again and expect exit 0.
- [ ] **Step 2: Release threshold.** Fill the "Release threshold" section in
  `reports/eval/SUMMARY.md`. Propose a pooled score ≥ 0.94 and no High-confidence wrong
  value in `events.onset_date` or `patient_age`. State the trade-off: the threshold
  would block today's extractor, and the date-order defect F-05 is the reason.
- [ ] **Step 3: `docs/FINDINGS.md`.** One `## F-xx` section per finding, F-01 to F-19.
  Each section has:
  - expected and observed behaviour;
  - impact;
  - the source requirement;
  - the test IDs;
  - the status (fixed in <SHA> / mitigated / reported only (extractor));
  - links to its captures.

  It also has an "Assumptions" section that copies spec §11, with the test that checks each one.
- [ ] **Step 4: `docs/RISK_MAP.md`.** A table of the four risks from spec §10:
  requirement, test IDs, level and observed result. Below it, the counts ("4 of 4
  automated, N passed"), the most consequential remaining gap, a plausible failure a
  green suite misses, and the exact assertion to add.
- [ ] **Step 5: `README.md`.** Keep the starter content, and add:
  - prerequisites, plus the venv and Playwright install commands;
  - `bash scripts/run_checks.sh`;
  - a test-level table with a `pytest -m <level>` example for each;
  - "What makes each gate fail";
  - links to the risk map, F-02 evidence, FINDINGS and the three eval summaries;
  - the coverage measured value, threshold and exclusion (frontend JS);
  - why `/test-api/reset` is never called;
  - which parts were verified only locally (Python 3.14 here vs 3.12 in CI);
  - the AI-use statement and one independent check (the manual probe scripts
    reproducing each defect before any test was written);
  - approximate active time;
  - the next check to add.
- [ ] **Step 6:** Run `bash scripts/run_checks.sh; echo exit=$?` and expect `exit=0`.
  Then commit: `git add -A && git commit -m "docs: findings, risk map, eval summaries and README handoff"`.
- [ ] **Step 7: Ask the owner before pushing** `work/test-suite` / merging to `main`. After
  the push, check the CI run on GitHub and record its link in the README.
