# Run 3

Reports scored: 10

| field | C | W | M | E | both absent | score |
|---|---|---|---|---|---|---|
| receipt_date | 10 | 0 | 0 | 0 | 0 | 1.000 |
| reporter_type | 10 | 0 | 0 | 0 | 0 | 1.000 |
| patient_age | 8 | 1 | 0 | 0 | 1 | 0.889 |
| events.term | 19 | 0 | 0 | 0 | 0 | 1.000 |
| events.serious | 17 | 0 | 2 | 0 | 0 | 0.895 |
| events.onset_date | 17 | 2 | 0 | 0 | 0 | 0.895 |
| **pooled** | 81 | 3 | 2 | 0 | 1 | 0.942 |

## High-confidence errors

| report | field | expected | actual |
|---|---|---|---|
| doc-05 | events.onset_date (Hepatic enzyme increased) | 2026-02-03 | 2026-03-02 |
| doc-08 | events.onset_date (Muscle pain) | 2026-06-05 | 2026-05-06 |
| doc-09 | patient_age | 0 | 8 |
