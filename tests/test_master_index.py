import hashlib
import json
from pathlib import Path

from biomass_model.master_index import (
    build_master_index,
    evidence,
    latest_master_index_path,
    verify_master_index,
)

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_master_index_v4_current_valid_and_v1_v3_preserved_historical():
    # Indice corrente v4; v1-v3 sao snapshots historicos (fontes evoluíram
    # apos geracao) declarados no mapa de snapshots v2; nao sao reverificados.
    v4_path = ROOT / "data/reference/validation/master_traceability_index_v4.json"
    actual = json.loads(v4_path.read_text(encoding="utf-8"))
    assert latest_master_index_path(ROOT) == v4_path
    assert actual["schema_version"] == "master_traceability_index_v4"
    assert actual["n_entries"] == len(actual["entries"]) == 72
    assert verify_master_index(actual, ROOT) == []
    preserved = {
        "master_traceability_index_v1.json": "3a558061",
        "master_traceability_index_v2.json": "f4a7e0a0",
        "master_traceability_index_v3.json": "6e178a20",
    }
    for name, prefix in preserved.items():
        path = ROOT / "data/reference/validation" / name
        assert _sha(path).startswith(prefix)
    snap_v2_path = (
        ROOT / "data/reference/validation/master_traceability_snapshots_v2.json"
    )
    snap_v2 = json.loads(snap_v2_path.read_text(encoding="utf-8"))
    assert snap_v2["schema_version"] == "master_traceability_snapshots_v2"
    by_version = {s["version"]: s for s in snap_v2["snapshots"]}
    for ver in (1, 2, 3):
        assert by_version[ver]["status"] == "historical_not_reverified"
        assert by_version[ver]["superseded_by"].endswith(
            "master_traceability_index_v4.json"
        )
    assert by_version[4]["status"] == "current"
    assert by_version[4]["sha256"] == _sha(v4_path)
    assert by_version[4]["superseded_by"] is None
    ids = {e["id"] for e in actual["entries"]}
    for needed in (
        "D-T61", "D-T62", "D-T63", "D-T64", "D-T65", "D-T66",
        "D-T67", "D-T68", "D-T69", "D-T70", "D-T71", "D-T72",
        "D-T73", "D-T74", "D-T75", "D-T76", "D-T77", "D-T78",
        "D-T79", "D-T80", "D-T81", "D-T82", "ready_r04_v3",
        "D-T7-passo56", "D-T7-passo57", "D-T7-passo58", "D-T7-passo59",
        "D-T7-passo60", "D-T7-passo61", "D-T7-passo62", "D-T7-passo63",
        "D-T7-passo64",
    ):
        assert needed in ids
    new_v4_files = {
        "data/reference/validation/rebuild_drill_v1.json",
        "data/reference/validation/coverage_baseline_v1.json",
        "data/reference/validation/backlog_feasibility_v2.json",
        "data/reference/validation/health_check_v1.json",
        "data/reference/validation/master_traceability_snapshots_v1.json",
        "data/reference/model_card_experimental_v2.json",
        "data/reference/validation/m1_data_request_packet_v1.json",
        "data/reference/validation/operational_runbook_v2.json",
    }
    for gate in ("G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7"):
        entry = next(e for e in actual["entries"] if e["id"] == gate)
        refs = {ev["path"] for ev in entry["evidence"]}
        assert any(p.endswith("_assessment_v3.json") for p in refs) or gate == "G2"
        assert "data/reference/dataset_card_ready_r04_v3_v1.json" in refs
        assert "data/reference/validation/coords_preflight_v1.json" in refs
        assert "data/reference/validation/open_decisions_v2.json" in refs
        assert "data/reference/validation/gate_closure_gaps_v1.json" in refs
        assert new_v4_files <= refs
        assert any(d.startswith("docs/184") for d in entry["docs"])
        assert any(d.startswith("docs/192") for d in entry["docs"])
    g7_v4 = json.loads(
        (ROOT / "data/reference/validation/g7_assessment_v4.json")
        .read_text(encoding="utf-8")
    )
    assert g7_v4["schema_version"] == "gate_assessment_v4"
    assert g7_v4["status"] == "parcial"
    assert g7_v4["result_note"]["passo"] == 54
    g7_v5 = json.loads(
        (ROOT / "data/reference/validation/g7_assessment_v5.json")
        .read_text(encoding="utf-8")
    )
    assert g7_v5["schema_version"] == "gate_assessment_v5"
    assert g7_v5["status"] == "parcial"
    assert g7_v5["result_note"]["passo"] == 63
    assert _sha(
        ROOT / "data/reference/validation/g7_assessment_v4.json"
    ).startswith("eb20bce9") or g7_v5["result_note"][
        "previous_v4_preserved"
    ] is True


def test_master_index_fixture_detects_tampered_evidence_and_unindexed_json(tmp_path):
    root = tmp_path
    val = root / "data/reference/validation"
    val.mkdir(parents=True)
    art = val / "ev_v1.json"
    art.write_text('{"a":1}', encoding="utf-8")
    (val / "g7_traceability_index_v9.json").write_text(json.dumps({
        "schema_version": "g7_traceability_index_v9",
        "artifacts": [{
            "path": "data/reference/validation/ev_v1.json",
            "sha256": _sha(art), "legacy": False, "frozen": False,
        }],
        "canonical_artifacts": [],
        "excluded": ["data/reference/validation/g7_traceability_index_v9.json"],
    }), encoding="utf-8")
    index = {
        "schema_version": "master_traceability_index_v1",
        "entries": [{
            "id": "R-X", "kind": "item", "status": "parcial",
            "evidence": [evidence(root, "data/reference/validation/ev_v1.json")],
            "docs": [], "blocker": None, "owner": "QA", "deadline": None,
        }],
    }
    assert verify_master_index(index, root) == []
    # evidencia adulterada -> falha
    art.write_text('{"a":2}', encoding="utf-8")
    issues = verify_master_index(index, root)
    assert any("hash divergente" in i for i in issues)
    # restaurar; novo JSON nao indexado no G7 -> falha (mesma guarda do Passo 33c)
    art.write_text('{"a":1}', encoding="utf-8")
    extra = val / "novo_v1.json"
    extra.write_text("{}", encoding="utf-8")
    issues2 = verify_master_index(index, root)
    assert any("nova_v1.json" in i or "novo_v1.json" in i for i in issues2)
