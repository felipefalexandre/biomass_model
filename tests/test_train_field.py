import json

import numpy as np
import pandas as pd

from biomass_model.training.field import train_field_model
from biomass_model.training.inference import predict_field_model


def _feature_table():
    rng = np.random.default_rng(42)
    rows = []
    centers = [(-50.0, -15.0), (-47.0, -15.0), (-44.0, -15.0)]
    for block, (lon0, lat0) in enumerate(centers):
        for i in range(10):
            lon = lon0 + rng.normal(0, 0.03)
            lat = lat0 + rng.normal(0, 0.03)
            ndvi = 0.5 + 0.1 * block + rng.normal(0, 0.01)
            elev = 500 + 50 * block + rng.normal(0, 5)
            agb = 10 + 100 * ndvi + 0.02 * elev + rng.normal(0, 1)
            rows.append({
                "observation_id": f"test:{block}:{i}",
                "source": "test",
                "lon": lon,
                "lat": lat,
                "agb_mg_ha": agb,
                "ls_ndvi": ndvi,
                "elev": elev,
                "fitofisionomia_group": "savanna",
                "biome": "Cerrado",
                "feature_na": False,
            })
    return pd.DataFrame(rows)


def test_train_field_model_spatial_buffer(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    out_dir = tmp_path / "model"
    result = train_field_model(
        csv, out_dir, block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    assert result["n"] == 30
    assert result["cv_mode"] in {"spatial_block_buffer", "spatial_group_buffer",
                                 "groupkfold_no_buffer"}
    assert result["oof_coverage"] == 1.0
    assert result["promotion_ready"] is True
    assert "ls_ndvi" in result["features"]
    assert result["overall"]["n"] == 30
    assert "uncertainty" in result
    assert result["uncertainty"]["overall"]["n"] == 30
    assert np.isfinite(result["overall"]["rmse"])
    assert (tmp_path / "model.joblib").exists()
    assert (tmp_path / "model.metrics.json").exists()
    predictions = pd.read_csv(tmp_path / "model.predictions.csv")
    assert len(predictions) == 30
    assert "pred" in predictions.columns
    payload = json.loads((tmp_path / "model.metrics.json").read_text(encoding="utf-8"))
    assert payload["target"] == "agb_mg_ha"


def test_train_field_model_biome_filter(tmp_path):
    frame = _feature_table()
    frame.loc[frame.index[:15], "biome"] = "Amazônia"
    csv = tmp_path / "features.csv"
    frame.to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "amazon", biome="Amazônia",
        block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=2, use_categoricals=False,
    )
    assert result["n"] == 15
    assert result["biome_filter"] == "Amazônia"
    assert result["overall"]["n"] == 15


def test_train_field_model_ridge(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "ridge", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3,
        use_categoricals=False, algorithm="ridge",
    )
    assert result["algorithm"] == "ridge"
    assert result["overall"]["n"] == 30
    assert (tmp_path / "ridge.joblib").exists()


def test_predict_field_model_flags(tmp_path):
    frame = _feature_table()
    frame["mapbiomas_class"] = 3
    csv = tmp_path / "features.csv"
    frame.to_csv(csv, index=False)
    train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=30, min_samples_leaf=1, min_test=3, use_categoricals=False,
        domain_classes=(3, 4),
    )
    pred_in = frame.copy()
    pred_in.loc[0, "ls_ndvi"] = np.nan
    pred_in.loc[1, "mapbiomas_class"] = 15
    out = tmp_path / "preds.csv"
    summary = predict_field_model(tmp_path / "model.joblib", pred_in, out)
    d = pd.read_csv(out)
    assert bool(d.loc[0, "nodata_flag"]) is True
    assert np.isnan(d.loc[0, "pred"])
    assert bool(d.loc[1, "outside_domain_flag"]) is True
    assert np.isnan(d.loc[1, "pred"])
    assert summary["n_nodata"] == 1
    assert summary["n_outside_domain"] == 1
    assert "extrapolation_flag" in d.columns


def test_predict_field_model(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    summary = predict_field_model(tmp_path / "model.joblib", csv,
                                  tmp_path / "predictions.csv")
    assert summary["n"] == 30
    assert "metrics" in summary
    assert np.isfinite(summary["metrics"]["rmse"])
    assert "aoa_fraction" in summary
    predictions = pd.read_csv(tmp_path / "predictions.csv")
    assert {"aoa_distance", "aoa_inside"} <= set(predictions.columns)
    assert (tmp_path / "predictions.csv").exists()
