import copy
import hashlib
import json
from pathlib import Path

from biomass_model.backlog_feasibility_deep import (
    probe_environment,
    validate_backlog_feasibility_v2,
)

ROOT = Path(__file__).resolve().parents[1]


def _current():
    return json.loads(
        (ROOT / "data/reference/validation/backlog_feasibility_v2.json")
        .read_text(encoding="utf-8")
    )


def test_backlog_feasibility_v2_current_blocked_and_v1_preserved():
    report = _current()
    assert report["schema_version"] == "backlog_feasibility_v2"
    assert validate_backlog_feasibility_v2(report, ROOT) == []
    assert report["status"] == "blocked"
    assert report["summary"]["by_status"] == {"blocked": 2}
    assert report["summary"]["any_pilot_allowed"] is False
    assert report["summary"]["pilot_executed"] is False
    assert report["summary"]["open_decisions_v3_created"] is False
    assert report["no_network_used"] and report["no_download_executed"]
    assert report["registry_changed"] is False
    v1 = ROOT / "data/reference/validation/backlog_feasibility_v1.json"
    assert hashlib.sha256(v1.read_bytes()).hexdigest() == (
        "363e352c447fead8149136eca79fcff2cba5f3890fd4e1f9c1d7ec645ee6bc32"
    )
    checks = report["environment_probe"]["checks"]
    assert all(c["status"] in {"available", "absent", "unknown"}
               for c in checks.values())
    for name, c in checks.items():
        if c["status"] == "available":
            assert c.get("evidence_commands")
    assert report["items"]["R-18"]["status"] == "blocked"
    assert report["items"]["R-19"]["status"] == "blocked"


def test_probe_absent_and_available_requires_evidence_command():
    checks, commands = probe_environment(
        which=lambda name: None,
        rscript_runner=lambda args: {"returncode": 1, "stdout": ""},
        spec_finder=lambda module: None,
        env={},
        config_paths=[],
    )
    assert checks["R"]["status"] == "absent"
    assert checks["Rscript"]["status"] == "absent"
    assert checks["sits_package"]["status"] == "unknown"  # sem Rscript
    assert checks["cube_credentials_config"]["status"] == "absent"
    assert checks["cubes_accessible_without_account"]["status"] == "unknown"
    assert checks["embedding_torch"]["status"] == "absent"
    assert checks["embedding_transformers"]["status"] == "absent"
    # simulacao: sits ausente com Rscript presente -> absent
    checks2, _ = probe_environment(
        which=lambda name: "/fake/Rscript" if name == "Rscript" else None,
        rscript_runner=lambda args: {
            "returncode": 0, "stdout": "FALSE", "stderr": "",
        },
        spec_finder=lambda module: None,
        env={}, config_paths=[],
    )
    assert checks2["Rscript"]["status"] == "available"
    assert checks2["Rscript"]["evidence_commands"]
    assert checks2["sits_package"]["status"] == "absent"
    assert checks2["sits_package"]["evidence_commands"]
    # validador falha se available sem comando de evidencia
    report = _current()
    report["environment_probe"]["checks"]["embedding_torch"]["status"] = "available"
    report["environment_probe"]["checks"]["embedding_torch"][
        "evidence_commands"
    ] = []
    issues = validate_backlog_feasibility_v2(report, ROOT)
    assert any("available sem comando de evidencia" in i for i in issues)
    bad = copy.deepcopy(_current())
    bad["items"]["R-18"]["status"] = "ok"
    bad["items"]["R-18"]["pilot_allowed"] = True
    issues2 = validate_backlog_feasibility_v2(bad, ROOT)
    assert any("R-18 deve permanecer blocked" in i for i in issues2)
    assert any("nao pode permitir" in i for i in issues2)
