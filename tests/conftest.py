import pytest

from harness.service import running_service
from tests.support.api import (DEFAULT_SEED, READER_TOKEN, REVIEWER_TOKEN, ApiClient)

LEVELS = {"unit", "integration", "security", "e2e", "perf"}


def pytest_addoption(parser):
    parser.addoption("--finding", default=None, help="run only tests linked to this finding, e.g. F-02")


def pytest_collection_modifyitems(config, items):
    wanted = config.getoption("--finding")
    selected, deselected = [], []
    for item in items:
        parts = item.path.parts
        if "tests" in parts:
            idx = len(parts) - 1 - parts[::-1].index("tests")
            if idx + 1 < len(parts) - 1 and parts[idx + 1] in LEVELS:
                item.add_marker(getattr(pytest.mark, parts[idx + 1]))
        if wanted:
            marker = item.get_closest_marker("finding")
            if marker is None or not marker.args or marker.args[0] != wanted:
                deselected.append(item)
                continue
        selected.append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected


@pytest.fixture(scope="session")
def service(tmp_path_factory):
    with running_service(tmp_path_factory.mktemp("service")) as svc:
        yield svc


@pytest.fixture(scope="session")
def base_url(service):
    return service.base_url


@pytest.fixture(scope="session")
def db_path(service):
    return service.db_path


@pytest.fixture(scope="session")
def reviewer(service):
    return ApiClient(service.base_url, REVIEWER_TOKEN)


@pytest.fixture(scope="session")
def reader(service):
    return ApiClient(service.base_url, READER_TOKEN)


@pytest.fixture(scope="session")
def anonymous(service):
    return ApiClient(service.base_url, None)


@pytest.fixture
def seed_case(reviewer):
    def seed(**overrides):
        r = reviewer.post("/test-api/seed", json=DEFAULT_SEED | overrides)
        assert r.status_code == 201, r.text
        return r.json()
    return seed


@pytest.fixture
def extract(reviewer):
    def run(doc: str):
        r = reviewer.post("/extract", json={"text": doc})
        assert r.status_code == 200, r.text
        return r.json()
    return run
