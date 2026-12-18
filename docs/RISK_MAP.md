# Risk map

Four highest risks, from the design spec. Test IDs are relative to `tests/`. Observed result is from the final `scripts/run_checks.sh` run (`reports/RUN_SUMMARY.md`: 159 passed, 0 failed). Findings are in [FINDINGS.md](FINDINGS.md).

| # | Risk | Requirement | Test IDs | Level | Observed result |
|---|---|---|---|---|---|
| 1 | A saved edit corrupts or loses case data (F-02, F-04) | catalog.json: each event has a stable `record_id`. openapi.yaml: rows not listed stay as they are. | `integration/api/test_patch_events.py::test_delete_and_edit_keeps_rows_by_id`, `integration/api/test_patch_events.py::test_age_saved_with_event_change`, `integration/storage/test_cases_module.py::test_module_delete_and_edit_keeps_rows_by_id`, `integration/storage/test_cases_module.py::test_module_age_saved_with_event_change`, `e2e/test_review_workflow.py::test_delete_and_edit_in_one_save[chromium]` | integration, e2e | Passed. Failed on the starter ([F-02 before](../reports/defects/F-02-before.txt), [after](../reports/defects/F-02-after.txt)). |
| 2 | An unauthorised write (F-07) | README roles table: Reader is read only. | `security/test_roles.py::test_reader_denied_writes[patch]`, `security/test_roles.py::test_reader_denied_writes[create-case]`, `e2e/test_ui_defects.py::test_reader_cannot_persist_edit[chromium]` | security, e2e | Passed. Failed on the starter ([F-07 before](../reports/defects/F-07-before.txt)). |
| 3 | Invalid or mis-coded data enters storage at creation (F-09, F-03) | catalog.json value rules and reporter codelist. | `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[age-121]`, `integration/api/test_create_case.py::test_invalid_supplied_value_rejected_and_no_case_created[future-receipt]`, `integration/api/test_create_case.py::test_reporter_value_wins_over_label`, `integration/storage/test_sqlite_readonly.py::test_extracted_case_stores_reporter_id` | integration, storage | Passed. Failed on the starter ([F-09 before](../reports/defects/F-09-before.txt), [F-03 before](../reports/defects/F-03-before.txt)). |
| 4 | High-confidence extractor errors reach a case unreviewed (F-05, F-18) | `expected/` labels for doc-05, doc-08, doc-09. | Extraction eval (no pytest ID): `evaluation/run_eval.py`; gate logic in `unit/test_eval_gate.py::test_run_below_floor_fails` | eval | Gate passed (pooled 0.9419 - 0.9535, floor 0.9419). The eval records 3 High-confidence wrong values in 3 of 3 runs ([SUMMARY](../reports/eval/SUMMARY.md)). The correct behaviour is not asserted and is not met. |

## Counts

4 of 4 risks have an automated check. 3 of 4 have a passing assertion of the correct behaviour (risks 1, 2 and 3). Risk 4 is measured, not asserted: the eval gate passes because its floor sits on the known errors.

## Most consequential remaining gap

Risk 4. No test says that a High-confidence value must be right, so the suite is green while the extractor is known to be wrong.

Plausible failure a green suite misses: a reviewer pastes doc-05 and creates the case. The extractor reads the European date `03/02/2026` as 2026-03-02 (expected 2026-02-03) with High confidence. The case is created and saved, the suite is green, and the wrong onset date is stored as if it were reliable.

Assertion to add, in `evaluation/run_eval.py` or its gate:

```python
# for every run summary
bad = [e for e in run["high_confidence_errors"]
       if e["field"].startswith("events.onset_date") or e["field"] == "patient_age"]
assert bad == []
```

This is the release threshold in [reports/eval/SUMMARY.md](../reports/eval/SUMMARY.md). It fails today with three entries (doc-05, doc-08, doc-09), so it needs a decision before it can go into CI.  The key and fields match `reports/eval/run-1/summary.json`.

## Other limits

- Coverage shows which lines ran, not what was asserted. F-02's code was executed by passing delete-only tests while the defect was live.
- Open residual items (lax `record_id` types, the seed "None" string) are listed in FINDINGS.md.
