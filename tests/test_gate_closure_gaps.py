import copy
import json
from pathlib import Path

from biomass_model.gate_gaps import (
    PLAN_GATES,
    validate_gate_closure_gaps,
)

ROOT = Path(__file__).resolve().parents[1]


def _current():
    return json.loads(
        (ROOT / "data/reference/validation/gate_closure_gaps_v1.json")
        .read_text(encoding="utf-8")
    )


def test_gate_closure_gaps_current_valid_and_no_status_change():
    report = _current()
    assert report["schema_version"] == "gate_closure_gaps_v1"
    assert validate_gate_closure_gaps(report, ROOT) == []
    assert report["status_changes"] == []
    assert report["statuses_applied"] is False
    assert report["summary"]["gates_complete_for_mrv"] == []
    for gate in PLAN_GATES:
        info = report["gates"][gate]
        assert info["criteria_objective"]
        assert info["next_status_proposed"]
        assert info["gaps"]
        for gap in info["gaps"]:
            assert gap["owner"] and gap["objective_criterion"]
            ev = gap["evidence_required"]
            assert ev["required_artifact"]
            current = ev["current_blocking_evidence"]
            assert len(current["sha256"]) == 64
            assert (ROOT / current["path"]).exists()
    for gate in ("G1", "G5", "G6"):
        info = report["maintenance_gates"][gate]
        assert info["status_changed"] is False
        assert info["exceptions"]


def test_gate_closure_gaps_fixture_rejects_missing_criterion_owner_evidence():
    report = _current()
    bad = copy.deepcopy(report)
    bad["gates"]["G2"]["criteria_objective"] = ""
    issues = validate_gate_closure_gaps(bad, ROOT)
    assert any("portao sem criterio objetivo: G2" in i for i in issues)
    bad2 = copy.deepcopy(report)
    bad2["gates"]["G3"]["gaps"][0]["owner"] = ""
    issues2 = validate_gate_closure_gaps(bad2, ROOT)
    assert any("gap sem dono: G3" in i for i in issues2)
    bad3 = copy.deepcopy(report)
    bad3["gates"]["G4"]["gaps"][0]["new_status_proposed"] = "fechado"
    del bad3["gates"]["G4"]["gaps"][0]["evidence_required"]
    issues3 = validate_gate_closure_gaps(bad3, ROOT)
    assert any("new_status_proposed sem evidence_required" in i for i in issues3)
    bad4 = copy.deepcopy(report)
    bad4["gates"]["G7"]["gaps"][0]["evidence_required"][
        "current_blocking_evidence"
    ]["sha256"] = "0" * 64
    issues4 = validate_gate_closure_gaps(bad4, ROOT)
    assert any("hash da evidencia bloqueadora divergente" in i for i in issues4)
    bad5 = copy.deepcopy(report)
    bad5["statuses_applied"] = True
    issues5 = validate_gate_closure_gaps(bad5, ROOT)
    assert any("statuses_applied deve ser false" in i for i in issues5)
