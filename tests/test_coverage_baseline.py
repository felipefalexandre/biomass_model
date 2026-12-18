import copy
import json
from pathlib import Path

from biomass_model.ci_policy import build_ci_plan
from biomass_model.coverage_baseline import (
    CRITICAL_TARGETS,
    check_coverage_regression,
    measure_coverage,
)

ROOT = Path(__file__).resolve().parents[1]


def _baseline():
    return json.loads(
        (ROOT / "data/reference/validation/coverage_baseline_v1.json")
        .read_text(encoding="utf-8")
    )


def test_coverage_baseline_current_measurement_has_no_regression():
    baseline = _baseline()
    assert baseline["schema_version"] == "coverage_baseline_v1"
    assert baseline["fallback_declared"] is True
    assert baseline["coverage_status"] == "unavailable"
    assert baseline["backend"] == "declared_static_fallback"
    assert baseline["guard_policy"]["drop_threshold_pp"] == 0.0
    assert set(baseline["critical_modules"]) == set(CRITICAL_TARGETS)
    for info in baseline["critical_modules"].values():
        assert info["coverage_pct"] is None
        assert info["fallback"]["n_tests_referencing"] > 0
    assert baseline["test_files"]
    current = measure_coverage(ROOT)
    assert check_coverage_regression(current, baseline) == []
    assert current["overall"]["n_test_functions"] >= baseline["overall"][
        "n_test_functions"
    ]


def test_coverage_guard_fixture_detects_drop_pp_and_fallback_regression():
    base = {
        "schema_version": "coverage_baseline_v1",
        "critical_modules": {
            "validation": {
                "coverage_pct": 80.0,
                "fallback": {"n_tests_referencing": 10,
                             "n_test_files_referencing": 3},
            },
            "process_guards": {
                "coverage_pct": None,
                "fallback": {"n_tests_referencing": 5,
                             "n_test_files_referencing": 2},
            },
        },
    }
    same = copy.deepcopy(base)
    assert check_coverage_regression(same, base) == []
    drop = copy.deepcopy(base)
    drop["critical_modules"]["validation"]["coverage_pct"] = 79.99
    issues = check_coverage_regression(drop, base)
    assert any("queda de cobertura em validation" in i and "0.01 p.p." in i
               for i in issues)
    improve = copy.deepcopy(base)
    improve["critical_modules"]["validation"]["coverage_pct"] = 85.0
    assert check_coverage_regression(improve, base) == []
    fb_drop = copy.deepcopy(base)
    fb_drop["critical_modules"]["process_guards"]["fallback"][
        "n_tests_referencing"
    ] = 4
    issues2 = check_coverage_regression(fb_drop, base)
    assert any("regressao fallback em process_guards" in i for i in issues2)


def test_coverage_optional_stage_keeps_existing_stages_unchanged():
    default = build_ci_plan()
    assert len(default) == 7
    with_integrity = build_ci_plan(with_integrity=True)
    assert len(with_integrity) == 8
    with_cov = build_ci_plan(with_coverage=True)
    assert len(with_cov) == 8
    assert [s["name"] for s in with_cov[:7]] == [s["name"] for s in default]
    extra = with_cov[-1]
    assert extra["name"] == "coverage_baseline"
    assert extra["command"] == "python tools/coverage_baseline.py --verify"
    assert extra["writes"] == []
    assert extra["writes_reference"] is False
    both = build_ci_plan(with_integrity=True, with_coverage=True)
    assert len(both) == 9
    assert [s["name"] for s in both] == [
        *[s["name"] for s in with_integrity],
        "coverage_baseline",
    ]
