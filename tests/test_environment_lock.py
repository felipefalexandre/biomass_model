import copy

from biomass_model.environment_lock import (
    build_environment_lock,
    check_environment_lock,
)
from biomass_model.reproducibility import environment_versions


def test_environment_lock_check_ok_for_matching_runtime():
    env = environment_versions()
    lock = build_environment_lock(date="2026-12-18", environment=env)
    assert lock["schema_version"] == "environment_lock_v1"
    assert lock["policy"]["decision"] == "D-T50"
    assert lock["policy"]["blob_joblib_byte_reproducible"] is False
    report = check_environment_lock(lock, current=env, date="2026-12-18")
    assert report["schema_version"] == "environment_lock_check_v1"
    assert report["status"] == "ok"
    assert report["n_divergences"] == 0
    assert report["divergences"] == []
    assert report["current_environment"]["python"] == env["python"]
    # idempotente e sem mutar lock
    before = copy.deepcopy(lock)
    report2 = check_environment_lock(lock, current=env)
    assert report2["status"] == "ok"
    assert lock == before


def test_environment_lock_check_detects_drift_when_lock_tampered():
    env = environment_versions()
    lock = build_environment_lock(date="2026-12-18", environment=env)
    tampered = copy.deepcopy(lock)
    tampered["environment"]["python"] = "0.0.0"
    tampered["environment"]["platform"] = "fake-platform"
    tampered["environment"]["packages"]["numpy"] = "0.0.0-drift"
    tampered["environment"]["packages"]["scikit-learn"] = None
    report = check_environment_lock(tampered, current=env, date="2026-12-18")
    assert report["status"] == "drift"
    fields = {d["field"] for d in report["divergences"]}
    assert fields == {
        "python", "platform", "packages.numpy", "packages.scikit-learn",
    }
    assert all("expected" in d and "actual" in d for d in report["divergences"])
    assert report["n_divergences"] == 4
