"""Concurrency correctness: parallel writes must neither collide nor be lost."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import requests

from tests.support.api import DEFAULT_SEED, REVIEWER_TOKEN, load_document
from tests.support.db import case_count, case_row
from tests.support.defects import known_defect

HEADERS = {"Authorization": f"Bearer {REVIEWER_TOKEN}"}
TIMEOUT = 30


def _run(fn, jobs):
    """Run fn over jobs on 20 threads; return all results once everything finished."""
    with ThreadPoolExecutor(max_workers=20) as pool:
        return list(pool.map(fn, jobs))


@known_defect("F-08")
def test_concurrent_creates_all_succeed(base_url, db_path, extract):
    extraction = extract(load_document("doc-01"))
    before = case_count(db_path)

    def seed(_):
        return requests.post(f"{base_url}/test-api/seed", json=DEFAULT_SEED,
                             headers=HEADERS, timeout=TIMEOUT)

    def create(_):
        return requests.post(f"{base_url}/cases", json={"extraction": extraction},
                             headers=HEADERS, timeout=TIMEOUT)

    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = [pool.submit(seed, i) for i in range(20)]
        futures += [pool.submit(create, i) for i in range(20)]
        responses = [f.result() for f in futures]

    statuses = Counter(r.status_code for r in responses)
    assert statuses == {201: 40}, f"status counts: {dict(statuses)}"
    ids = [r.json()["case_id"] for r in responses]
    assert len(set(ids)) == 40
    assert case_count(db_path) == before + 40


def test_concurrent_edits_on_different_cases(base_url, db_path, seed_case):
    ids = [seed_case()["case_id"] for _ in range(20)]

    def edit(i):
        return requests.patch(f"{base_url}/cases/{ids[i]}", json={"patient_age": 50 + i},
                              headers=HEADERS, timeout=TIMEOUT)

    responses = _run(edit, range(20))
    statuses = Counter(r.status_code for r in responses)
    assert statuses == {200: 20}, f"status counts: {dict(statuses)}"
    for i, case_id in enumerate(ids):
        assert case_row(db_path, case_id)["patient_age"] == 50 + i
