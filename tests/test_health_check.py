import hashlib
import json
from pathlib import Path

from biomass_model.health_check import (
    DEFAULT_CHECK_NAMES,
    run_health_check,
)

ROOT = Path(__file__).resolve().parents[1]


def _ok_fixture(root):
    return {"status": "ok"}


def test_health_check_fixture_all_checks_ok_and_no_change(tmp_path):
    names = list(DEFAULT_CHECK_NAMES)
    assert len(names) == 11
    checkers = [(name, _ok_fixture) for name in names]
    out = tmp_path / "health_fixture.json"
    report = run_health_check(
        tmp_path, checkers=checkers, out_path=out, date="2026-12-18",
        write=True,
    )
    assert report["schema_version"] == "health_check_v1"
    assert report["status"] == "ok"
    assert report["n_checks"] == 11
    assert [c["name"] for c in report["checks"]] == names
    assert report["failed_checks"] == []
    assert report["wrote"] is True
    assert report["status_action"] == "initial_status"
    h1 = hashlib.sha256(out.read_bytes()).hexdigest()
    again = run_health_check(
        tmp_path, checkers=checkers, out_path=out, date="2026-12-18",
        write=True,
    )
    assert again["status_action"] == "no_change_no_new_status"
    assert again["wrote"] is False
    assert hashlib.sha256(out.read_bytes()).hexdigest() == h1
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["status"] == "ok" and saved["n_checks"] == 11


def test_health_check_fixture_injected_failure_reports_check_name(tmp_path):
    names = list(DEFAULT_CHECK_NAMES)
    checkers = []
    for name in names:
        if name == "integrity_monitor":
            checkers.append((name, lambda root: {
                "status": "failed", "issues": ["falha_injetada"],
            }))
        else:
            checkers.append((name, _ok_fixture))
    out = tmp_path / "health_fixture_fail.json"
    report = run_health_check(
        tmp_path, checkers=checkers, out_path=out, date="2026-12-18",
        write=True,
    )
    assert report["status"] == "failed"
    assert report["failed_checks"] == ["integrity_monitor"]
    failed = next(c for c in report["checks"]
                  if c["name"] == "integrity_monitor")
    assert failed["status"] == "failed"
    assert "falha_injetada" in failed["issues"]
    assert report["wrote"] is True
    # check-only nao grava
    before = out.read_bytes()
    check = run_health_check(
        tmp_path, checkers=checkers, out_path=out, date="2026-12-18",
        write=False,
    )
    assert check["status_action"] == "check_only"
    assert check["wrote"] is False
    assert out.read_bytes() == before


def test_runbook_v2_cadence_and_v1_preserved():
    v1_path = ROOT / "data/reference/validation/operational_runbook_v1.json"
    v2_path = ROOT / "data/reference/validation/operational_runbook_v2.json"
    assert hashlib.sha256(v1_path.read_bytes()).hexdigest().startswith(
        "3e51c4f1"
    )
    v2 = json.loads(v2_path.read_text(encoding="utf-8"))
    assert v2["schema_version"] == "operational_runbook_v2"
    assert v2["previous_version"]["sha256"].startswith("3e51c4f1")
    assert v2["cadence"]["health_check"]["command"] == (
        "python tools/health_check.py"
    )
    assert any(c["step"] == "health_check" for c in v2["commands"])
    assert any(c["step"] == "health_check_full" for c in v2["commands"])
    from biomass_model.runbook import verify_runbook
    assert verify_runbook(v2, ROOT) == []
    assert verify_runbook(
        json.loads(v1_path.read_text(encoding="utf-8")), ROOT
    ) == []
