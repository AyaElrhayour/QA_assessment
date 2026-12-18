from evaluation.gate import EXPECTED_REPORTS, POOLED_FLOOR, check_gate

REPORTS = [f"doc-{i:02d}" for i in range(1, 11)]


def run(n, score, reports=REPORTS):
    return {"run": n, "reports": list(reports), "pooled": {"score": score}}


def test_floor_value():
    assert POOLED_FLOOR == 81 / 86


def test_runs_at_floor_pass():
    assert check_gate([run(1, 81 / 86), run(2, 82 / 86), run(3, 83 / 86)]) == []


def test_run_below_floor_fails():
    assert check_gate([run(1, 81 / 86), run(2, 80 / 86)])


def test_undefined_score_fails():
    assert check_gate([run(1, None)])


def test_fewer_than_ten_reports_fail():
    assert check_gate([run(1, 1.0, REPORTS[:9])])


def test_no_runs_fail():
    assert check_gate([])


def test_messages_name_failing_run():
    msgs = check_gate([run(1, 0.95), run(2, 0.5), run(3, 0.95)])
    assert len(msgs) == 1 and msgs[0].startswith("run-2")


def test_expected_reports_constant_and_nine_fail_by_default():
    assert EXPECTED_REPORTS == 10
    msgs = check_gate([run(1, 1.0, REPORTS[:9])], expected_reports=EXPECTED_REPORTS)
    assert msgs and "9 reports" in msgs[0]
