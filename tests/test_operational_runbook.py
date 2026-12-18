import hashlib
import json
from pathlib import Path

from biomass_model.runbook import build_operational_runbook, verify_runbook

ROOT = Path(__file__).resolve().parents[1]


def test_runbook_current_verifies_and_cites_key_artifacts():
    runbook = json.loads(
        (ROOT / "data/reference/validation/operational_runbook_v1.json")
        .read_text(encoding="utf-8")
    )
    assert runbook["schema_version"] == "operational_runbook_v1"
    assert runbook["key_artifacts"]
    assert all(a["sha256"] and len(a["sha256"]) == 64
               for a in runbook["key_artifacts"])
    assert verify_runbook(runbook, ROOT) == []
    assert runbook["prohibitions"]
    assert runbook["state"]["registry"]["champions"] == 0
    assert "M1" in runbook["milestones_order"]


def test_runbook_verifier_fails_on_changed_hash_fixture(tmp_path):
    art = tmp_path / "data/reference/validation/ev.json"
    art.parent.mkdir(parents=True)
    art.write_text('{"x":1}', encoding="utf-8")
    sha = hashlib.sha256(art.read_bytes()).hexdigest()
    runbook = {
        "schema_version": "operational_runbook_v1",
        "key_artifacts": [
            {"path": "data/reference/validation/ev.json", "sha256": sha,
             "role": "fixture"},
        ],
    }
    assert verify_runbook(runbook, tmp_path) == []
    art.write_text('{"x":2}', encoding="utf-8")
    issues = verify_runbook(runbook, tmp_path)
    assert any("hash do artefato-chave mudou" in i for i in issues)
    art.unlink()
    issues2 = verify_runbook(runbook, tmp_path)
    assert any("ausente" in i for i in issues2)


def test_build_runbook_fixture_has_commands_prohibitions_and_hashes(tmp_path):
    # fixture minima com artefatos vazios (dict) para os status/estado
    done = {
        "data/reference/model_registry/registry.json": {"models": []},
        "data/reference/validation/g0_assessment_v1.json": {"status": "parcial"},
        "data/reference/validation/g1_assessment_v1.json": {"status": "fechado_com_excecoes"},
        "data/reference/validation/g2_acceptance_current_v1.json":
            {"status": "blocked", "g2_closed": False},
        "data/reference/validation/g3_assessment_v2.json": {"status": "parcial"},
        "data/reference/validation/g4_assessment_v2.json": {"status": "parcial"},
        "data/reference/validation/g5_assessment_v1.json": {"status": "fechado_com_excecoes"},
        "data/reference/validation/g6_assessment_v1.json": {"status": "fechado_com_excecoes_conhecidas"},
        "data/reference/validation/g7_assessment_v2.json": {"status": "parcial"},
        "data/reference/validation/r06_status_v1.json":
            {"status": "blocked_waiting_real_data", "milestones": {"M1": {"status": "blocked"}}},
    }
    for rel, payload in done.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")
    rb = build_operational_runbook(tmp_path, date="2026-12-18")
    assert rb["state"]["gates"]["G3"] == "parcial"
    assert rb["state"]["g2_closed"] is False
    assert rb["commands"] and rb["prohibitions"]
    assert verify_runbook(rb, tmp_path) != []  # demais key_artifacts ausentes na fixture
