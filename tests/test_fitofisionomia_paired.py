import numpy as np
import pandas as pd

from biomass_model.fitofisionomia_paired import (
    PAIRED_SCHEMA_VERSION,
    _one_hot_group,
    decide_adoption,
    run_fitofisionomia_paired,
)


def _fixture():
    rows = []
    rng = np.random.default_rng(0)
    for i in range(36):
        lon = -50.0 + (i % 6) * 0.6 + (i % 2) * 0.01
        lat = -15.0 + (i // 6) * 0.6
        feature = float(i)
        group = "forest" if i % 3 else "savanna"
        biome = "Amazônia" if i % 2 else "Cerrado"
        source = "S1" if i < 18 else "S2"
        rows.append({
            "lon": lon, "lat": lat, "source": source, "biome": biome,
            "fitofisionomia_group": group,
            "s2_ndvi": feature, "elev": float(i % 5),
            "agb_total_mg_ha": 20.0 + 2.0 * feature + (5.0 if group == "forest" else 0.0)
            + rng.normal(0, 0.5),
        })
    return pd.DataFrame(rows)


def test_one_hot_group_fits_levels_on_train_only():
    train = pd.DataFrame({"fitofisionomia_group": ["forest", "savanna", "forest"]})
    test = pd.DataFrame({"fitofisionomia_group": ["forest", "ecotone", None]})
    tr, te = _one_hot_group(train, test)
    assert set(tr.columns) == {
        "cat_fitofisionomia_group_forest", "cat_fitofisionomia_group_savanna",
    }
    assert tr["cat_fitofisionomia_group_forest"].tolist() == [1, 0, 1]
    assert te["cat_fitofisionomia_group_forest"].tolist() == [1, 0, 0]
    assert te["cat_fitofisionomia_group_savanna"].tolist() == [0, 0, 0]


def test_decide_adoption_requires_consistent_gain():
    good = {
        "spatial": {"overall": {"r2_delta": 0.03, "rmse_delta": -2.0,
                                "bias_abs_delta": -0.1, "coverage_delta": 0.0,
                                "width_delta": -1.0},
                    "by_biome": {"Amazônia": {"r2_delta": 0.02, "rmse_delta": -1.0},
                                 "Cerrado": {"r2_delta": 0.01, "rmse_delta": -0.5}}},
        "loso": {"overall": {"r2_delta": 0.0, "rmse_delta": -0.5}},
    }
    assert decide_adoption(good)["status"] == "candidato_a_challenger_com_G2"
    bad = {**good, "spatial": {
        "overall": {**good["spatial"]["overall"], "width_delta": 2.0},
        "by_biome": good["spatial"]["by_biome"],
    }}
    out = decide_adoption(bad)
    assert out["status"] == "avaliado_mantido_bloqueado"
    assert "width_worse" in out["failed_criteria"]


def test_paired_report_protocol_no_champion(tmp_path):
    csv = tmp_path / "fixture.csv"
    _fixture().to_csv(csv, index=False)
    report = run_fitofisionomia_paired(
        csv, seed=7, n_estimators=10, fold_schemes=("spatial", "loso"),
    )
    assert report["schema_version"] == PAIRED_SCHEMA_VERSION
    assert report["n"] == 36
    assert report["registry_changed"] is False
    assert report["champion"] is False
    assert report["retrain_executed"] is False
    for scheme in ("spatial", "loso"):
        block = report["fold_schemes"][scheme]
        assert block["n_folds"] >= 1
        assert set(block["candidates"]) == {
            "baseline_rf", "baseline_plus_fitofisionomia_group",
        }
        for cand in block["candidates"].values():
            assert cand["oof_coverage"] == 1.0
            assert cand["leakage_checks"]["preprocess_fit_on_train_only"] is True
            assert cand["leakage_checks"]["test_target_not_used"] is True
        assert "comparison" in block
        assert block["comparison"]["overall"]["rmse_delta"] == (
            block["candidates"]["baseline_plus_fitofisionomia_group"]["overall"]["rmse"]
            - block["candidates"]["baseline_rf"]["overall"]["rmse"]
        )
    assert report["decision"]["status"] in {
        "avaliado_mantido_bloqueado", "candidato_a_challenger_com_G2",
    }
    assert "D-T26" in report["decision"]["note"]
