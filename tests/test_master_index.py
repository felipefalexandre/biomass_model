import hashlib
import json
from pathlib import Path

from biomass_model.master_index import (
    build_master_index,
    evidence,
    verify_master_index,
)

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_master_index_current_is_valid_when_latest_g7_covers_all():
    # Apos o G7 v6 existir, o indice mestre v3 deve verificar sem issues;
    # v1 e v2 sao preservados (v2 e snapshot historico anterior a evolucao
    # de ci_local/docs169, nao e reverificado).
    actual = json.loads(
        (ROOT / "data/reference/validation/master_traceability_index_v3.json")
        .read_text(encoding="utf-8")
    )
    assert actual["schema_version"] == "master_traceability_index_v3"
    assert verify_master_index(actual, ROOT) == []
    v1_path = ROOT / "data/reference/validation/master_traceability_index_v1.json"
    assert _sha(v1_path).startswith("3a558061")
    v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    assert v1["schema_version"] == "master_traceability_index_v1"
    assert verify_master_index(v1, ROOT) == []
    v2_path = ROOT / "data/reference/validation/master_traceability_index_v2.json"
    assert _sha(v2_path).startswith("f4a7e0a0")
    v2 = json.loads(v2_path.read_text(encoding="utf-8"))
    assert v2["schema_version"] == "master_traceability_index_v2"
    ids = {e["id"] for e in actual["entries"]}
    for needed in (
        "D-T61", "D-T62", "D-T63", "D-T64", "D-T65", "D-T66",
        "D-T67", "D-T68", "D-T69", "D-T70", "D-T71", "D-T72",
        "D-T73", "D-T74", "ready_r04_v3",
    ):
        assert needed in ids
    for gate in ("G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7"):
        entry = next(e for e in actual["entries"] if e["id"] == gate)
        refs = {ev["path"] for ev in entry["evidence"]}
        assert any(p.endswith("_assessment_v3.json") for p in refs) or gate == "G2"
        assert "data/reference/dataset_card_ready_r04_v3_v1.json" in refs
        assert "data/reference/validation/coords_preflight_v1.json" in refs
        assert "data/reference/validation/open_decisions_v2.json" in refs
        assert "data/reference/validation/gate_closure_gaps_v1.json" in refs
    g7_v4 = json.loads(
        (ROOT / "data/reference/validation/g7_assessment_v4.json")
        .read_text(encoding="utf-8")
    )
    assert g7_v4["schema_version"] == "gate_assessment_v4"
    assert g7_v4["status"] == "parcial"
    assert g7_v4["result_note"]["passo"] == 54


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
