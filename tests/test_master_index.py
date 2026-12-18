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
    # Apos o G7 v4 existir, o indice mestre atual deve verificar sem issues.
    actual = json.loads(
        (ROOT / "data/reference/validation/master_traceability_index_v1.json")
        .read_text(encoding="utf-8")
    )
    assert verify_master_index(actual, ROOT) == []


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
