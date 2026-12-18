from harness.service import PROJECT_ROOT


def test_health_is_public_and_ok(anonymous):
    r = anonymous.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_service_uses_isolated_db(service):
    assert service.db_path.exists()
    assert PROJECT_ROOT not in service.db_path.parents  # never the starter's data/minicase.db
