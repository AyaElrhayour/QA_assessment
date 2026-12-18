# F-02: Delete plus edit in one save changes the wrong row

## Expected behaviour

A save may delete some events and edit others. Each edited event must be
written to the row that carries its own `record_id`. Rows that are not listed
in the save stay as they are, and deleted rows are removed.

## Observed behaviour

When `deleted_record_ids` is non-empty, `_save_events` in
`app/minicase/cases.py` pairs the stored rows with the submitted updates by
position (`zip(existing, updates)`) instead of by `record_id`. After a delete,
the positions no longer line up, so the edit lands on a different row.

Starter output (`reports/defects/F-02-before.txt`, commit
`a860bf03d0e32fd6432143b771e22afa8a2c5320`):

```
{1: {'term': 'Charlie edited', 'serious': False, 'onset_date': '2025-01-07'}} != {1: {'term': 'Alpha', 'serious': False, 'onset_date': '2025-01-05'}}
{3: {'term': 'Charlie', 'serious': False, 'onset_date': '2025-01-07'}} != {3: {'term': 'Charlie edited', 'serious': False, 'onset_date': '2025-01-07'}}
```

```
{4: ('Rash, generalised', True, '2025-01-07')} != {4: ('Headache', False, '2025-01-05')}
{6: ('Rash', False, '2025-01-07')} != {6: ('Rash, generalised', True, '2025-01-07')}
```

The edit went onto the first row, and the row that should have changed was
left as it was.

Manual confirmation in a real browser: after deleting "Blurred vision" and
renaming "Rash" to "Rash, generalised" in one save, the page showed "Saved."
but the rename had landed on record 1 ("Severe headache") and wiped its onset
date, while "Rash" was unchanged.

## Impact

Silent data corruption on a normal reviewer action, with a success message. A
reviewer loses the first event's term and onset date, and the intended edit is
lost. In a safety-case record, this can change what is reported.

## Requirement and fixture sources

- Catalog: "Each row has a stable record_id".
- Contract: "rows not listed stay as they are".
- Brief: "identify events by their stored IDs".

## Tests

Known-defect tests, now `fixed_defect("F-02")`:

- API: `tests/integration/api/test_patch_events.py::test_delete_and_edit_keeps_rows_by_id`
- Module: `tests/integration/storage/test_cases_module.py::test_module_delete_and_edit_keeps_rows_by_id`
- UI-04: `tests/e2e/test_review_workflow.py::test_delete_and_edit_in_one_save[chromium]`

Neighbouring tests that show what is preserved:

- Edit only: `tests/integration/api/test_patch_events.py::test_edit_only_changes_that_row`
  and `tests/integration/storage/test_cases_module.py::test_module_edit_only`
- Delete only: `tests/integration/api/test_patch_events.py::test_delete_only`
- Delete and add: `tests/integration/api/test_patch_events.py::test_delete_and_add`

## Commands

- Before: `pytest --runxfail --finding F-02` (3 failed on the starter)
- After: `pytest --finding F-02` (3 passed)

## Fix

Remove the `if deleted:` / `zip` branch. Update each event by its own
`ev.record_id`, then delete `deleted`, then insert new events.

## Evidence

- Before SHA: `a860bf03d0e32fd6432143b771e22afa8a2c5320` (untouched starter,
  same application code as baseline `0edc02f`)
- After SHA: `725ba82b48a21b8d89b2e7cf9f446ebce393ca37`
- Before capture: [reports/defects/F-02-before.txt](../reports/defects/F-02-before.txt)
- After capture: [reports/defects/F-02-after.txt](../reports/defects/F-02-after.txt)
