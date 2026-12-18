import copy
import json
from pathlib import Path

from biomass_model.model_card_v2 import verify_model_card_v2

ROOT = Path(__file__).resolve().parents[1]


def _current():
    return json.loads(
        (ROOT / "data/reference/model_card_experimental_v2.json")
        .read_text(encoding="utf-8")
    )


def test_model_card_v2_current_has_all_limitations_and_hashes():
    card = _current()
    assert card["schema_version"] == "model_card_experimental_v2"
    assert card["experimental"] is True
    assert card["champion"] is False
    assert card["mrv_ready"] is False
    assert card["g2_closed"] is False
    assert "approved_by" not in card
    assert verify_model_card_v2(card, ROOT) == []
    ids = {l["id"] for l in card["limitations"]}
    assert {"R-16", "R-24", "D-T17", "G2", "G4", "AOA",
            "G5-JOBLIB", "DATASET", "G7"} <= ids
    texts = {l["id"]: l["statement"] for l in card["limitations"]}
    assert "800" not in texts["G4"] or "799.20" in texts["G4"]
    assert "0.811" in texts["AOA"]
    assert "divergence_high=True" in texts["R-24"]
    assert "G5-JOBLIB-BLOB-NAO-DETERMINISTICO" in texts["G5-JOBLIB"]
    for rel, info in card["evidence"].items():
        assert (ROOT / rel).exists()
        assert len(info["sha256"]) == 64
    # cards anteriores preservados
    assert (
        ROOT / "data/reference/validation/model_card_reissue_v2.json"
    ).exists()


def test_model_card_v2_rejects_hash_divergence_approved_by_and_mrv_ready():
    card = _current()
    bad_hash = copy.deepcopy(card)
    first = next(iter(bad_hash["evidence"]))
    bad_hash["evidence"][first]["sha256"] = "0" * 64
    issues = verify_model_card_v2(bad_hash, ROOT)
    assert any("hash divergente no artefato citado" in i for i in issues)
    bad_appr = copy.deepcopy(card)
    bad_appr["approved_by"] = "alguem"
    issues2 = verify_model_card_v2(bad_appr, ROOT)
    assert any("approved_by proibido" in i for i in issues2)
    bad_mrv = copy.deepcopy(card)
    bad_mrv["mrv_ready"] = True
    issues3 = verify_model_card_v2(bad_mrv, ROOT)
    assert any("mrv_ready=true proibido" in i for i in issues3)
    bad_lim = copy.deepcopy(card)
    bad_lim["limitations"][0]["evidence"][0]["sha256"] = "0" * 64
    issues4 = verify_model_card_v2(bad_lim, ROOT)
    assert any("hash de evidencia de limitacao divergente" in i for i in issues4)
