# Findings

Test IDs come from `pytest --collect-only -q`. Run one finding with `pytest --finding F-xx`. Starter output is shown with `pytest --runxfail`. Paths are relative to `docs/`; test IDs are relative to `tests/`.

| ID | Finding | Status |
|---|---|---|
| [F-01](#f-01) | UI term input allows 500 characters | fixed in 0ff586d |
| [F-02](#f-02) | Delete and edit in one save changes the wrong event row | fixed in 725ba82 |
| [F-03](#f-03) | Case created from extraction stores the reporter label, not the codelist ID | fixed in b2cb905 |
| [F-04](#f-04) | Save with event changes drops patient_age | fixed in 5917dae |
| [F-05](#f-05) | Extractor reads dd/mm dates as mm/dd with High confidence | reported only |
| [F-06](#f-06) | patient_age 120 rejected | fixed in 40e9f09 |
| [F-07](#f-07) | Reader token can save a case | fixed in 9abb5ba |
| [F-08](#f-08) | Concurrent creates fail with 500 | fixed in 7be811b |
| [F-09](#f-09) | POST /cases accepts invalid supplied values | fixed in e1196cc |
| [F-10](#f-10) | Malformed extraction returns 500 | fixed in e1196cc |
| [F-11](#f-11) | UI saves unknown serious as false | fixed in 3f40202 |
| [F-12](#f-12) | Case list renders stored values as HTML | mitigated |
| [F-13](#f-13) | Create button has no error handling and allows double create | fixed in 33a2b31 |
| [F-14](#f-14) | Role switch leaves the editor open | fixed in 8461629 |
| [F-15](#f-15) | Changing receipt date does not recheck stored onset dates | fixed in c80a522 |
| [F-16](#f-16) | Wrong value types accepted | fixed in 9a6736c |
| [F-17](#f-17) | Unknown routes do not use the Errors shape | fixed in 13edd27 |
| [F-18](#f-18) | Extractor reads "8 months" as age 8 with High confidence | reported only |
| [F-19](#f-19) | Extractor returns random serious for hospitalisation wording | reported only |

## F-01

**UI term input allows 500 characters**

- Expected: Term input stops at 255 characters.
- Observed: Input accepts 500; the API then rejects the save.
- Impact: Reviewer types a long term and the save fails late.
- Source requirement: catalog.json term max_length 255
- Tests: `e2e/test_ui_defects.py::test_term_input_limit_matches_catalog[chromium]`
- Status: fixed in 0ff586d
- Captures: [before](../reports/defects/F-01-before.txt), [after](../reports/defects/F-01-after.txt)

## F-02

**Delete and edit in one save changes the wrong event row**

- Expected: Each edit is written to the row with its own `record_id`; unlisted rows stay.
- Observed: `_save_events` paired rows by position, so after a delete the edit landed on another row.
- Impact: A reviewer's edit silently changes a different adverse event while the UI shows "Saved."
- Source requirement: catalog.json (stable record_id); openapi.yaml (rows not listed stay as they are)
- Tests: `e2e/test_review_workflow.py::test_delete_and_edit_in_one_save[chromium]`, `integration/api/test_patch_events.py::test_delete_and_edit_keeps_rows_by_id`, `integration/storage/test_cases_module.py::test_module_delete_and_edit_keeps_rows_by_id`
- Status: fixed in 725ba82 (write-up: [DEFECT-F-02.md](DEFECT-F-02.md))
- Captures: [before](../reports/defects/F-02-before.txt), [after](../reports/defects/F-02-after.txt)

## F-03

**Case created from extraction stores the reporter label, not the codelist ID**

- Expected: `reporter_type` is stored as the codelist ID; the value wins over the label.
- Observed: The label was stored. Value 2 with label "Lawyer" gave 4; an unknown label read back as null.
- Impact: Reporter type is wrong or lost in storage.
- Source requirement: catalog.json reporter_type codelist; spec §11
- Tests: `integration/api/test_create_case.py::test_reporter_value_wins_over_label`, `integration/storage/test_sqlite_readonly.py::test_extracted_case_stores_reporter_id`
- Status: fixed in b2cb905
- Captures: [before](../reports/defects/F-03-before.txt), [after](../reports/defects/F-03-after.txt)

## F-04

**Save with event changes drops patient_age**

- Expected: `patient_age` is saved with every save.
- Observed: A save that touched events dropped the age but marked it Reviewed.
- Impact: Age is lost while the case looks reviewed.
- Source requirement: openapi.yaml PATCH /cases/{case_id}
- Tests: `integration/api/test_patch_events.py::test_age_saved_with_event_change`, `integration/storage/test_cases_module.py::test_module_age_saved_with_event_change`
- Status: fixed in 5917dae
- Captures: [before](../reports/defects/F-04-before.txt), [after](../reports/defects/F-04-after.txt)

## F-05

**Extractor reads dd/mm dates as mm/dd with High confidence**

- Expected: doc-05 and doc-08 onsets match `expected/`.
- Observed: doc-05 onset 2026-03-02 (expected 2026-02-03); doc-08 onset 2026-05-06 (expected 2026-06-05); both High, 3 of 3 runs.
- Impact: A wrong date marked High reaches a case unreviewed.
- Source requirement: expected/doc-05.json, expected/doc-08.json
- Tests: none (covered by the extraction eval, not by a pytest assertion)
- Status: reported only (extractor, fixed baseline)
- Captures: [eval SUMMARY](../reports/eval/SUMMARY.md), [scored run-1](../reports/eval/run-1/scored/doc-05.json)

## F-06

**patient_age 120 rejected**

- Expected: Ages 0 to 120 inclusive are accepted.
- Observed: 120 was rejected.
- Impact: Valid reports cannot be saved.
- Source requirement: catalog.json patient_age range
- Tests: `integration/api/test_catalog_rules.py::test_patient_age_boundaries[120-200]`, `unit/test_validation.py::test_age_upper_boundary_accepts_120`
- Status: fixed in 40e9f09
- Captures: [before](../reports/defects/F-06-before.txt), [after](../reports/defects/F-06-after.txt)

## F-07

**Reader token can save a case**

- Expected: PATCH needs the reviewer role.
- Observed: Reader PATCH succeeded.
- Impact: A read-only role can change case data.
- Source requirement: README roles table; openapi.yaml
- Tests: `e2e/test_ui_defects.py::test_reader_cannot_persist_edit[chromium]`, `security/test_roles.py::test_reader_denied_writes[patch]`
- Status: fixed in 9abb5ba
- Captures: [before](../reports/defects/F-07-before.txt), [after](../reports/defects/F-07-after.txt)

## F-08

**Concurrent creates fail with 500**

- Expected: Parallel creates all succeed with unique IDs.
- Observed: IDs came from `COUNT(*)+1` and collided (161 of 200 failed in the probe).
- Impact: Cases cannot be created under load.
- Source requirement: openapi.yaml POST /cases
- Tests: `perf/test_concurrency.py::test_concurrent_creates_all_succeed`
- Status: fixed in 7be811b
- Captures: [before](../reports/defects/F-08-before.txt), [after](../reports/defects/F-08-after.txt)

## F-09

**POST /cases accepts invalid supplied values**

- Expected: Invalid values give 422 and no case.
- Observed: Future date, age 500, unknown reporter, non-date strings and bogus confidence all gave 201.
- Impact: Invalid data enters storage.
- Source requirement: catalog.json rules; openapi.yaml
- Tests: `security/test_markup.py::test_markup_in_extracted_date_is_rejected`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[future-receipt]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[age-121]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[reporter-6]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[term-256]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[html-receipt]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[age-string]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[bogus-confidence]`
- Status: fixed in e1196cc
- Captures: [before](../reports/defects/F-09-before.txt), [after](../reports/defects/F-09-after.txt)

## F-10

**Malformed extraction returns 500**

- Expected: Structurally invalid extraction gives 422 in the Errors shape.
- Observed: 500 with `text/plain`.
- Impact: Clients get no usable error.
- Source requirement: openapi.yaml Errors schema
- Tests: `integration/api/test_create_case.py::test_malformed_extraction_is_422_json[event-not-object]`, `integration/api/test_create_case.py::test_malformed_extraction_is_422_json[field-is-string]`, `integration/api/test_create_case.py::test_malformed_extraction_is_422_json[missing-age]`
- Status: fixed in e1196cc
- Captures: [before](../reports/defects/F-10-before.txt), [after](../reports/defects/F-10-after.txt)

## F-11

**UI saves unknown serious as false**

- Expected: `serious` stays null unless the reviewer sets it.
- Observed: Editing any part of an event row turned null into false.
- Impact: An undetermined seriousness becomes a firm "no".
- Source requirement: catalog.json serious (nullable)
- Tests: `e2e/test_ui_defects.py::test_unknown_serious_not_saved_as_false[chromium]`
- Status: fixed in 3f40202
- Captures: [before](../reports/defects/F-11-before.txt), [after](../reports/defects/F-11-after.txt)

## F-12

**Case list renders stored values as HTML**

- Expected: Stored values are shown as text.
- Observed: The list built cells with `innerHTML`.
- Impact: Stored markup could execute.
- Source requirement: security
- Tests: `security/test_markup.py::test_markup_in_extracted_date_is_rejected`
- Status: mitigated: the F-09 server-side validation rejects markup in dates and codes. The test checks only that the server rejects the markup. The UI's `innerHTML` sink itself is not exercised, because the server now rejects every value that reaches the list; the UI still uses `innerHTML`.
- Captures: no before/after capture

## F-13

**Create button has no error handling and allows double create**

- Expected: Errors are shown; one click makes one case.
- Observed: Failures were silent; a double click created two cases.
- Impact: Duplicate cases and lost errors.
- Source requirement: UI behaviour
- Tests: `e2e/test_ui_defects.py::test_failed_create_shows_error[chromium]`, `e2e/test_ui_defects.py::test_double_click_creates_one_case[chromium]`
- Status: fixed in 33a2b31
- Captures: [before](../reports/defects/F-13-before.txt), [after](../reports/defects/F-13-after.txt)

## F-14

**Role switch leaves the editor open**

- Expected: Switching to Reader closes the editor.
- Observed: The editor and Save stayed active.
- Impact: Reader sees a writable-looking editor.
- Source requirement: README roles table
- Tests: `e2e/test_ui_defects.py::test_role_switch_closes_editor[chromium]`
- Status: fixed in 8461629
- Captures: [before](../reports/defects/F-14-before.txt), [after](../reports/defects/F-14-after.txt)

## F-15

**Changing receipt date does not recheck stored onset dates**

- Expected: The 10-year onset rule is rechecked against the new receipt date.
- Observed: Stored onsets were not rechecked.
- Impact: Stored data can break the rule.
- Source requirement: catalog.json onset rule
- Tests: `integration/api/test_create_case.py::test_draft_onset_checked_when_receipt_completed`
- Status: fixed in c80a522
- Captures: [before](../reports/defects/F-15-before.txt), [after](../reports/defects/F-15-after.txt)

## F-16

**Wrong value types accepted**

- Expected: Strict integers and ISO dates.
- Observed: `patient_age: true` stored as 1; string reporter and serious accepted. Extended to dates: the lax pydantic date accepted `0` and `"0"` as 1970-01-01 and truncated `"2025-01-09T00:00:00"`. Found while reviewing the F-09 fix.
- Impact: Wrong types are stored as valid values.
- Source requirement: openapi.yaml schemas
- Tests: `integration/api/test_catalog_rules.py::test_strict_integer_types[age-bool]`, `integration/api/test_catalog_rules.py::test_strict_integer_types[reporter-string]`, `integration/api/test_catalog_rules.py::test_strict_integer_types[event-serious-string]`, `integration/api/test_catalog_rules.py::test_strict_date_types[receipt-int]`, `integration/api/test_catalog_rules.py::test_strict_date_types[receipt-numeric-string]`, `integration/api/test_catalog_rules.py::test_strict_date_types[receipt-datetime]`, `integration/api/test_catalog_rules.py::test_strict_date_types[onset-datetime]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[receipt-int]`
- Status: fixed in 9a6736c
- Captures: [before](../reports/defects/F-16-before.txt) (predates the date params), [dates before](../reports/defects/F-16-dates-before.txt) (the 5 date params failing at c80a522, 200/201 instead of 422, run with the test files from 9a6736c), [after](../reports/defects/F-16-after.txt)

## F-17

**Unknown routes do not use the Errors shape**

- Expected: 404 uses the Errors shape.
- Observed: `{"detail": ...}`.
- Impact: Clients cannot parse the error.
- Source requirement: openapi.yaml Errors schema
- Tests: `integration/api/test_contract.py::test_unknown_route_uses_errors_shape`
- Status: fixed in 13edd27
- Captures: [before](../reports/defects/F-17-before.txt), [after](../reports/defects/F-17-after.txt)

## F-18

**Extractor reads "8 months" as age 8 with High confidence**

- Expected: doc-09 age is 0.
- Observed: 8, High, 3 of 3 runs.
- Impact: A wrong age marked High reaches a case unreviewed.
- Source requirement: expected/doc-09.json
- Tests: none (covered by the extraction eval, not by a pytest assertion)
- Status: reported only (extractor, fixed baseline)
- Captures: [eval SUMMARY](../reports/eval/SUMMARY.md), [scored run-1](../reports/eval/run-1/scored/doc-09.json)

## F-19

**Extractor returns random serious for hospitalisation wording**

- Expected: `serious` is True for doc-03 and doc-07 hospitalisation events.
- Observed: True or null at random between runs; the eval lists the varying cells (for example doc-07 Fall with hip fracture).
- Impact: Seriousness is sometimes left undetermined.
- Source requirement: expected/doc-03.json, expected/doc-07.json
- Tests: none (covered by the extraction eval, not by a pytest assertion)
- Status: reported only (extractor, fixed baseline)
- Captures: [eval SUMMARY](../reports/eval/SUMMARY.md) (varying cells)

## Residual observations

Open, low impact.

- `record_id` and `deleted_record_ids` still accept `"3"` and `true` (lax int). Unknown IDs are still rejected.
- The test-only `/test-api/seed` stores a null `reporter_type` as the literal string "None". It reads back as null.
- The extractor returns events in random order between runs (doc-02, doc-08, doc-10). Term pairing in the eval makes the scores order-independent.

## Manual confirmation

Done in a real Chrome browser, driven by the AI assistant through the Claude in Chrome extension on the owner's machine, before and after the fixes.

On the starter: F-02, F-04, F-07 and F-01 were reproduced, each with a green "Saved." banner.

After the fixes (commit 7be811b), all checks passed:

- F-13: double-clicking Create on the doc-01 report created exactly one case (MC-0001).
- F-01: the term input has `maxlength` 255.
- F-02 and F-04: one save deleted "Blurred vision", renamed "Rash" to "Rash, generalised" and set the age to 77. After reload, the API and the page showed record 1 "Severe headache" with onset 2026-03-10 kept, record 3 "Rash, generalised", age 77, and patient_age confidence Reviewed.
- F-14: switching to Reader with a case open hid the editor.
- F-07: as Reader, the save showed "Save failed: This action needs the reviewer role", and the API age stayed 77.
- F-11: an event with null serious showed an indeterminate checkbox. Saving a term edit showed "Save failed: events[0].serious: is required". The API kept serious null and the term unchanged.

## Assumptions

From the design spec section 11.

| Assumption | Checked by |
|---|---|
| For an extraction's reporter type, `value` (the ID) wins over `label`. A non-null value must be a codelist ID. A label that disagrees is ignored, not rejected. | `integration/api/test_create_case.py::test_reporter_value_wins_over_label`; `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[reporter-6]` |
| In a draft from `POST /cases`, any field may be null. A supplied value is checked with the same rules as PATCH and seed. The 10-year onset rule applies only when both dates are present. | `integration/api/test_create_case.py::test_draft_with_nulls_is_created`; `integration/api/test_create_case.py::test_draft_onset_checked_when_receipt_completed`; `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[future-receipt]` |
| Partial event updates are not supported: an edited event row is sent whole (term and serious required), matching what the UI sends. | No dedicated test. Observed in the F-11 browser check (the API rejected a row without `serious`). |
| "8 months" should be age 0 (from `expected/doc-09.json`), so the extractor's 8 is a wrong High prediction. | The extraction eval (see F-18), not a pytest test. |
