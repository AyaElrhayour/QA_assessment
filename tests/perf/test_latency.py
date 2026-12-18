"""Latency smoke budget for reads."""

import statistics
import time

import requests

from tests.support.api import REVIEWER_TOKEN

HEADERS = {"Authorization": f"Bearer {REVIEWER_TOKEN}"}


def test_read_latency_budget(base_url, seed_case):
    case_id = seed_case()["case_id"]
    samples = []
    with requests.Session() as session:
        for _ in range(100):
            start = time.perf_counter()
            r = session.get(f"{base_url}/cases/{case_id}", headers=HEADERS, timeout=30)
            samples.append(time.perf_counter() - start)
            assert r.status_code == 200
    p50 = statistics.median(samples)
    p95 = statistics.quantiles(samples, n=20)[18]
    # Localhost reads take about 10 ms; 0.5 s is a ~50x margin so the test only
    # trips on real regressions, not on a noisy CI machine.
    assert p95 < 0.5, f"p50={p50 * 1000:.1f} ms, p95={p95 * 1000:.1f} ms"
