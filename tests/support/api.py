"""HTTP client and shared request data."""

from pathlib import Path

import requests

REVIEWER_TOKEN = "reviewer-token-7f3a"
READER_TOKEN = "reader-token-2c9d"

DEFAULT_SEED = {
    "receipt_date": "2025-01-10",
    "reporter_type": 1,
    "patient_age": 40,
    "events": [
        {"term": "Headache", "serious": False, "onset_date": "2025-01-05"},
        {"term": "Nausea", "serious": True, "onset_date": "2025-01-06"},
    ],
}

DOCUMENTS_DIR = Path(__file__).resolve().parents[2] / "documents"


class ApiClient:
    def __init__(self, base_url: str, token: str | None):
        self.base_url = base_url
        self.token = token

    def _request(self, method: str, path: str, **kw) -> requests.Response:
        headers = dict(kw.pop("headers", None) or {})
        if self.token:
            headers.setdefault("Authorization", f"Bearer {self.token}")
        kw.setdefault("timeout", 10)
        return requests.request(method, self.base_url + path, headers=headers, **kw)

    def get(self, path, **kw):
        return self._request("GET", path, **kw)

    def post(self, path, json=None, **kw):
        return self._request("POST", path, json=json, **kw)

    def patch(self, path, json=None, **kw):
        return self._request("PATCH", path, json=json, **kw)


def load_document(name: str) -> str:
    return (DOCUMENTS_DIR / f"{name}.txt").read_text(encoding="utf-8")
