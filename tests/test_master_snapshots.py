import hashlib
import json
from pathlib import Path

from biomass_model.master_snapshots import (
    check_traceability_coverage,
    validate_master_snapshots,
)

ROOT = Path(__file__).resolve().parents[1]


def test_master_snapshots_v1_and_v2_mark_historical_and_current():
    v1_path = ROOT / "data/reference/validation/master_traceability_snapshots_v1.json"
    assert hashlib.sha256(v1_path.read_bytes()).hexdigest().startswith(
        "c7d9d131"
    )
    report_v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    assert report_v1["schema_version"] == "master_traceability_snapshots_v1"
    assert validate_master_snapshots(report_v1, ROOT) == []
    by_v1 = {s["version"]: s for s in report_v1["snapshots"]}
    for ver in (1, 2):
        assert by_v1[ver]["status"] == "historical_not_reverified"
        assert by_v1[ver]["superseded_by"].endswith(
            "master_traceability_index_v3.json"
        )
    assert by_v1[3]["status"] == "current"
    assert by_v1[3]["superseded_by"] is None

    v2_path = ROOT / "data/reference/validation/master_traceability_snapshots_v2.json"
    assert v2_path.exists()
    report_v2 = json.loads(v2_path.read_text(encoding="utf-8"))
    assert report_v2["schema_version"] == "master_traceability_snapshots_v2"
    assert validate_master_snapshots(report_v2, ROOT) == []
    by_version = {s["version"]: s for s in report_v2["snapshots"]}
    for ver in (1, 2, 3):
        assert by_version[ver]["status"] == "historical_not_reverified"
        assert by_version[ver]["superseded_by"].endswith(
            "master_traceability_index_v4.json"
        )
        path = ROOT / by_version[ver]["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == by_version[ver][
            "sha256"
        ]
    assert by_version[4]["status"] == "current"
    assert by_version[4]["superseded_by"] is None
    v4_path = ROOT / "data/reference/validation/master_traceability_index_v4.json"
    assert by_version[4]["sha256"] == hashlib.sha256(
        v4_path.read_bytes()
    ).hexdigest()
    # v1/v2/v3 nao foram regravados
    assert hashlib.sha256((ROOT / "data/reference/validation/"
        "master_traceability_index_v1.json").read_bytes()).hexdigest().startswith(
        "3a558061"
    )
    assert hashlib.sha256((ROOT / "data/reference/validation/"
        "master_traceability_index_v2.json").read_bytes()).hexdigest().startswith(
        "f4a7e0a0"
    )
    assert hashlib.sha256((ROOT / "data/reference/validation/"
        "master_traceability_index_v3.json").read_bytes()).hexdigest().startswith(
        "6e178a20"
    )
    # estado atual: todo JSON indexado no G7 mais recente ou declarado historico
    assert check_traceability_coverage(ROOT) == []


def test_snapshot_guard_accepts_declared_historical_and_rejects_unindexed(tmp_path):
    val = tmp_path / "data/reference/validation"
    val.mkdir(parents=True)
    old = val / "old_v1.json"
    old.write_text('{"old":1}', encoding="utf-8")
    old_sha = hashlib.sha256(old.read_bytes()).hexdigest()
    new = val / "novo_v1.json"
    new.write_text("{}", encoding="utf-8")
    g7 = {
        "schema_version": "g7_traceability_index_v9",
        "artifacts": [],
        "canonical_artifacts": [],
        "excluded": [
            "data/reference/validation/g7_traceability_index_v9.json",
            "data/reference/validation/master_traceability_snapshots_v1.json",
        ],
    }
    # G7 cobre old_v1? nao; snapshot map declara old_v1 historico
    idx = val / "g7_traceability_index_v9.json"
    idx.write_text(json.dumps(g7), encoding="utf-8")
    snap = {
        "schema_version": "master_traceability_snapshots_v9",
        "current": "data/reference/validation/master_traceability_index_v4.json",
        "snapshots": [{
            "version": 1, "path": "data/reference/validation/old_v1.json",
            "sha256": old_sha, "bytes": old.stat().st_size,
            "status": "historical_not_reverified",
            "superseded_by": "data/reference/validation/master_traceability_index_v4.json",
            "reason": "declarado historico",
        }],
    }
    (val / "master_traceability_snapshots_v1.json").write_text(
        json.dumps(snap), encoding="utf-8",
    )
    issues = check_traceability_coverage(tmp_path)
    # old_v1 declarado historico passa; novo_v1 nao indexado nem historico falha
    assert any("novo_v1.json" in i for i in issues)
    assert not any("old_v1.json" in i for i in issues)
    # remover novo_v1 -> passa
    new.unlink()
    assert check_traceability_coverage(tmp_path) == []
