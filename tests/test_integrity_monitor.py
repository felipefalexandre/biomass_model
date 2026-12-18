import hashlib
import json
import shutil
from pathlib import Path

from biomass_model.ci_policy import build_ci_plan
from biomass_model.integrity_monitor import (
    DATASET_CARD,
    MANIFEST,
    MASTER_V2,
    PRODUCT_RASTERS,
    READY_CSV,
    REGISTRY,
    build_integrity_report,
    run_integrity_monitor,
)

ROOT = Path(__file__).resolve().parents[1]


def _copy_fixture(tmp_path):
    files = {
        READY_CSV, MANIFEST, DATASET_CARD, REGISTRY, MASTER_V2,
        *PRODUCT_RASTERS.keys(),
    }
    master = json.loads((ROOT / MASTER_V2).read_text(encoding="utf-8"))
    for entry in master.get("entries") or []:
        for ev in entry.get("evidence") or []:
            rel = str(ev.get("path") or "").replace("\\", "/")
            if rel.startswith("data/reference/"):
                files.add(rel)
    for rel in sorted(files):
        src = ROOT / rel
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return tmp_path


def test_integrity_monitor_current_and_fixture_clean_ok_and_no_change(tmp_path):
    current = json.loads(
        (ROOT / "data/reference/validation/data_integrity_monitor_v1.json")
        .read_text(encoding="utf-8")
    )
    assert current["schema_version"] == "data_integrity_monitor_v1"
    assert current["status"] == "ok"
    assert current["divergences"] == []
    assert all(current["checks"].values())
    fresh = build_integrity_report(ROOT, date="2026-12-18")
    assert fresh["status"] == "ok"
    assert fresh["state_fingerprint"] == current["state_fingerprint"]

    fx = _copy_fixture(tmp_path)
    report = build_integrity_report(fx, date="2026-12-18")
    assert report["status"] == "ok", report["divergences"]
    out = fx / "data/reference/validation/drill_integrity_monitor_out.json"
    first = run_integrity_monitor(fx, out_path=out, date="2026-12-18")
    assert first["status"] == "ok" and first["wrote"] is True
    assert first["status_action"] == "initial_status"
    h1 = hashlib.sha256(out.read_bytes()).hexdigest()
    second = run_integrity_monitor(fx, out_path=out, date="2026-12-18")
    assert second["status_action"] == "no_change_no_new_status"
    assert second["wrote"] is False
    assert hashlib.sha256(out.read_bytes()).hexdigest() == h1
    check = run_integrity_monitor(fx, out_path=out, write=False)
    assert check["status_action"] == "check_only"
    assert check["wrote"] is False


def test_integrity_monitor_fixture_detects_tampered_artifact_and_raster(tmp_path):
    fx = _copy_fixture(tmp_path)
    # adulterar um artefato data/reference referenciado no mestre v2
    target = fx / "data/reference/validation/g7_assessment_v3.json"
    target.write_bytes(target.read_bytes() + b" ")
    report = build_integrity_report(fx, date="2026-12-18")
    assert report["status"] == "drift"
    assert report["checks"]["reference_vs_master_v2"] is False
    divs = [d for d in report["divergences"]
            if d["check"] == "reference_vs_master_v2"]
    assert any(d["path"].endswith("g7_assessment_v3.json")
               and d["expected"] != d["actual"] for d in divs)
    out = fx / "data/reference/validation/drill_integrity_drift.json"
    drift = run_integrity_monitor(fx, out_path=out, date="2026-12-18")
    assert drift["status"] == "drift" and drift["wrote"] is True
    # adulterar raster de produto -> drift com hashes divergentes
    fx2 = _copy_fixture(tmp_path / "raster")
    raster_rel = next(iter(PRODUCT_RASTERS))
    raster = fx2 / raster_rel
    raster.write_bytes(raster.read_bytes() + b"x")
    report2 = build_integrity_report(fx2, date="2026-12-18")
    assert report2["status"] == "drift"
    assert report2["checks"]["product_rasters"] is False
    assert any(d["check"] == "product_rasters" and d["path"] == raster_rel
               and d["expected"] != d["actual"]
               for d in report2["divergences"])


def test_integrity_optional_stage_does_not_alter_the_seven_default_stages():
    default_plan = build_ci_plan()
    assert len(default_plan) == 7
    assert [s["name"] for s in default_plan] == [
        "lint_ast", "pytest_junit", "process_guards",
        "verify_environment_lock", "verify_master_index", "verify_runbook",
        "audit_g7_check_only",
    ]
    with_integrity = build_ci_plan(with_integrity=True)
    assert len(with_integrity) == 8
    assert [s["name"] for s in with_integrity[:7]] == [
        s["name"] for s in default_plan
    ]
    extra = with_integrity[-1]
    assert extra["name"] == "integrity_monitor"
    assert extra["command"] == "python tools/integrity_monitor.py --check-only"
    assert extra["writes"] == []
    assert extra["writes_reference"] is False
    assert extra["network"] is False
    assert extra["git_push"] is False
