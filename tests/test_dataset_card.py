import hashlib
import json
from pathlib import Path

from biomass_model.dataset_card import (
    DATASET_CARD_SCHEMA_VERSION,
    build_dataset_card,
    verify_dataset_card,
)

ROOT = Path(__file__).resolve().parents[1]


def _fixture_root(tmp_path):
    csv_rel = Path("data/processed/feature_store/biome/ready_r04_v3.csv")
    manifest_rel = Path("data/reference/validation/ready_r04_v3.manifest.json")
    csv_path = tmp_path / csv_rel
    manifest_path = tmp_path / manifest_rel
    csv_path.parent.mkdir(parents=True)
    manifest_path.parent.mkdir(parents=True)
    csv_text = (
        "observation_id,source,biome,year,lat,lon,license,"
        "agb_total_mg_ha,mapbiomas_class\n"
        "id1,IFN_SFB,Cerrado,2018,-15.0,-47.0,CC BY,100.0,3\n"
        "id2,MARACA_PPBIO,Amazônia,2019,3.4,-61.4,CC BY 4.0,150.0,3\n"
    )
    csv_path.write_text(csv_text, encoding="utf-8")
    csv_sha = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    manifest = {
        "schema_version": "fixture_manifest",
        "export_version": "ready_r04_v3",
        "output": {"path": str(csv_rel).replace("\\", "/"), "rows": 2,
                   "columns": 9, "sha256": csv_sha},
        "source": {"ready_csv": "legacy.csv", "rows": 2, "sha256": "a" * 64},
        "plausibility": {"n": 2, "n_flagged": 0},
        "training_use": {"historical_csvs": "fixture",
                         "historical_csvs_frozen": [{"csv": "a.csv"}]},
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return csv_path, manifest_path


def test_dataset_card_current_verifies_against_actual_hashes():
    card = json.loads(
        (ROOT / "data/reference/dataset_card_ready_r04_v3_v1.json")
        .read_text(encoding="utf-8")
    )
    assert card["schema_version"] == DATASET_CARD_SCHEMA_VERSION
    assert card["experimental"] is True
    assert card["champion"] is False
    assert card["mrv_ready"] is False
    assert card["g2_closed"] is False
    assert card["scope"]["n_rows"] == 599
    assert card["files"]["ready_r04_v3_csv"]["sha256"].startswith("29ed02f2")
    assert card["files"]["manifest"]["sha256"].startswith("b4ad7a34")
    assert verify_dataset_card(card, ROOT) == []


def test_dataset_card_fixture_fails_on_csv_manifest_hash_mismatch(tmp_path):
    csv_path, manifest_path = _fixture_root(tmp_path)
    card = build_dataset_card(tmp_path, date="2026-12-18")
    assert card["experimental"] is True
    assert verify_dataset_card(card, tmp_path) == []
    # CSV adulterado -> falha de hash e divergencia com manifesto
    csv_path.write_text(
        csv_path.read_text(encoding="utf-8").replace("100.0", "101.0"),
        encoding="utf-8",
    )
    issues = verify_dataset_card(card, tmp_path)
    assert any("hash divergente" in issue or "manifesto output.sha256" in issue
               for issue in issues)
    # restaurar CSV; manifesto adulterado -> falha
    csv_path.write_text(
        csv_path.read_text(encoding="utf-8").replace("101.0", "100.0"),
        encoding="utf-8",
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["output"]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    issues2 = verify_dataset_card(card, tmp_path)
    assert any("manifesto" in issue or "manifest" in issue for issue in issues2)
