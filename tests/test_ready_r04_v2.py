import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from biomass_model.target_export import build_ready_r04_v2


def _ready_csv(path):
    pd.DataFrame({
        "observation_id": ["a", "b", "c", "d", "e"],
        "site": ["1", "2", "3", "4", "5"],
        "agb_mg_ha": [20.0, 30.0, 10.0, 5.0, 1944.75],
        "mapbiomas_class": [3, 4, 33, None, 15],
    }).to_csv(path, index=False)
    return path


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_ready_r04_v2_export_excludes_fallback_and_is_deterministic(tmp_path):
    ready = _ready_csv(tmp_path / "ready.csv")
    out = tmp_path / "ready_r04_v2.csv"
    manifest = tmp_path / "ready_r04_v2.manifest.json"
    historical = [{"csv": "historico.csv", "sha256": "a" * 64, "n_rows": 2,
                   "status": "frozen_historical_no_overwrite"}]

    first = build_ready_r04_v2(
        ready, out, manifest, generated_at="2026-12-15T00:00:00+00:00",
        historical_csvs=historical,
    )
    assert first["target_version"] == "agb_target_v1"
    assert first["target"]["definitions"] == {"total_v1": 3}
    assert first["target"]["n_woody_fallback_excluded"] == 2
    reasons = {item["reason"] for item in first["target"]["excluded_woody_fallback"]}
    assert reasons == {"unknown_class", "mapbiomas_class_missing"}
    assert first["consistency"]["total_eq_woody_plus_nonwoody"] is True
    assert first["consistency"]["low_le_total_le_high"] is True
    assert first["consistency"]["max_abs_residual_total_minus_parts"] == 0.0
    assert first["plausibility"]["n_flagged"] == 1
    assert any("acima_limite_plausivel" in item["reason"]
               for item in first["plausibility"]["outliers"])

    table = pd.read_csv(out)
    assert len(table) == 3
    assert set(table["agb_target_definition"]) == {"total_v1"}
    assert {"plausibility_flag", "plausibility_reason",
            "agb_total_mg_ha", "agb_woody_mg_ha",
            "agb_nonwoody_mg_ha"}.issubset(table.columns)
    assert "plausibility_reason" in table.columns
    assert (table["plausibility_reason"].fillna("") != "").any()
    # caminho keep: >500 com classe mantida permanece e recebe motivo
    kept_outlier = table.set_index("observation_id").loc["e"]
    assert float(kept_outlier["agb_total_mg_ha"]) > 500
    assert str(kept_outlier["plausibility_flag"]).lower() == "true"
    assert "acima_limite_plausivel" in str(kept_outlier["plausibility_reason"])
    assert first["output"]["sha256"] == _sha(out)

    saved = json.loads(Path(manifest).read_text(encoding="utf-8"))
    assert saved["training_use"]["historical_csvs_frozen"] == historical
    assert "ready_r04_v2.csv" in saved["training_use"]["new_training_input"]
    out_bytes = Path(out).read_bytes()
    manifest_bytes = Path(manifest).read_bytes()

    second = build_ready_r04_v2(
        ready, out, manifest, generated_at="2026-12-15T00:00:00+00:00",
        historical_csvs=historical,
    )
    assert Path(out).read_bytes() == out_bytes
    assert Path(manifest).read_bytes() == manifest_bytes
    assert second["output"]["sha256"] == first["output"]["sha256"]


def test_ready_r04_v2_never_overwrites_legacy_ready_or_features_ready(tmp_path):
    ready = _ready_csv(tmp_path / "ready.csv")
    original = ready.read_bytes()
    with pytest.raises(ValueError, match="sobrescrever"):
        build_ready_r04_v2(ready, tmp_path / "ready.csv", tmp_path / "m.json")
    features = tmp_path / "features_ready.csv"
    features.write_text("x\n1\n", encoding="utf-8")
    features_bytes = features.read_bytes()
    with pytest.raises(ValueError, match="sobrescrever"):
        build_ready_r04_v2(ready, features, tmp_path / "m.json")
    assert ready.read_bytes() == original
    assert features.read_bytes() == features_bytes


def test_ready_r04_v3_preserves_v2_and_records_class_provenance(tmp_path):
    from biomass_model.target_export import build_ready_r04_v3

    ready = _ready_csv(tmp_path / "ready.csv")
    v2_out = tmp_path / "ready_r04_v2.csv"
    v2_manifest = tmp_path / "ready_r04_v2.manifest.json"
    build_ready_r04_v2(ready, v2_out, v2_manifest,
                       generated_at="2026-12-15T00:00:00+00:00")
    v2_bytes = v2_out.read_bytes()
    v2_manifest_bytes = v2_manifest.read_bytes()

    layer = tmp_path / "static.csv"
    pd.DataFrame({
        "observation_id": ["c", "d", "e"],
        "mapbiomas_class": [33, 3, 15],
    }).to_csv(layer, index=False)
    v3_out = tmp_path / "ready_r04_v3.csv"
    v3_manifest = tmp_path / "ready_r04_v3.manifest.json"
    manifest = build_ready_r04_v3(
        ready, v3_out, v3_manifest, class_layer_csv=layer,
        generated_at="2026-12-15T00:00:00+00:00",
    )
    assert v2_out.read_bytes() == v2_bytes
    assert v2_manifest.read_bytes() == v2_manifest_bytes
    assert manifest["export_version"] == "ready_r04_v3"
    assert manifest["class_provenance"]["recovered"] == 1
    assert "root_cause" in manifest
    assert "population_decision_d_t13" in manifest
    # v3 nao pode escrever por cima de v2
    with pytest.raises(ValueError, match="sobrescrever"):
        build_ready_r04_v3(ready, v2_out, v3_manifest, class_layer_csv=layer)
