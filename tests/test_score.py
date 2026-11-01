"""M1 and M2 scoring on small hand-made runs."""
import pytest

from wpc import score


def test_score_matches_inside_the_tolerance_only():
    truth = [{"start_s": 6000, "stop_s": 12000}]
    assert score.match_runs([{"start_min": 104, "stop_min": 196}], truth)
    assert not score.match_runs([{"start_min": 106, "stop_min": 200}], truth)
    assert not score.match_runs([{"start_min": 100, "stop_min": 206}], truth)


def test_score_scenario_counts_and_error():
    day = 86400
    truth = {"faults": {"reservoir": [], "source": [{"start_min": 16 * 1440, "minutes": 60}]},
             "runs": [{"start_s": 15 * day, "stop_s": 15 * day + 7200, "q_true": 200.0, "burst": False, "open": False},
                      {"start_s": 16 * day, "stop_s": 16 * day + 7200, "q_true": 200.0, "burst": False, "open": False}]}
    good = {"start_min": 15 * 1440, "stop_min": 15 * 1440 + 120, "checks": [], "q_whole": 190.0, "q_reservoir": 210.0,
            "q_source": 200.0, "q_kink": 205.0}
    extra = {**good, "start_min": 20 * 1440, "stop_min": 20 * 1440 + 120, "checks": ["level"]}
    for t in truth["runs"]:
        t["pump"], t["outflow_mean"] = 0, 80.0
    good["demand_before"], good["demand_after"] = 90.0, 90.0
    row = score.score_scenario(truth, [good, extra])
    assert row["demand_gaps"] == pytest.approx([0.05])
    assert (row["true"], row["detected"], row["matched"], row["calm_true"], row["calm_matched"]) == (2, 2, 1, 1, 1)
    assert row["failed"] == {"level": 1} and row["errors"]["q_kink"] == pytest.approx([0.025])
    pooled = score.pool_rows([row])
    assert pooled["m1_recall"] == 0.5 and pooled["m1_precision"] == 0.5
    assert pooled["m2"]["q_whole"]["median_abs"] == pytest.approx(0.05)


def test_reference_counts_stop_at_the_window_and_can_ignore_one_check():
    day = 86400
    truth = {"runs": [{"start_s": s * day, "stop_s": s * day + 7200, "pump": p} for s, p in ((3, 0), (4, 1), (16, 0))]}
    run = lambda s, checks: {"start_min": s * 1440, "stop_min": s * 1440 + 120, "checks": checks}
    runs = [run(3, []), run(4, ["demand"]), run(16, [])]
    assert score.reference_counts(truth, runs) == {"14": [1, 0], "21": [2, 0]}
    assert score.reference_counts(truth, runs, ("demand",)) == {"14": [1, 1], "21": [2, 1]}
    runs[1]["checks"] = ["demand", "level"]
    assert score.reference_counts(truth, runs, ("demand",))["21"] == [2, 0]
