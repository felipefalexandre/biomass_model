import json

import joblib
import numpy as np
import pandas as pd
import pytest

from biomass_model.training.field import train_field_model
from biomass_model.training.inference import predict_field_model
from biomass_model.vegetation_mask import canonical_domain_classes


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
                "mapbiomas_class": 3,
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


def test_train_field_model_excludes_woody_fallback_by_default(tmp_path):
    frame = _feature_table()
    frame["agb_target_definition"] = "total_v1"
    frame.loc[frame.index[-5:], "agb_target_definition"] = "woody_fallback"
    csv = tmp_path / "features_mixed.csv"
    frame.to_csv(csv, index=False)

    default = train_field_model(
        csv, tmp_path / "default", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    assert default["n"] == 25
    assert default["dropped_woody_fallback"] == 5
    assert default["n_woody_fallback_in_input"] == 5
    assert default["woody_fallback_allowed"] is False

    allowed = train_field_model(
        csv, tmp_path / "allowed", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
        allow_woody_fallback=True,
    )
    assert allowed["n"] == 30
    assert allowed["dropped_woody_fallback"] == 0
    assert allowed["n_woody_fallback_in_input"] == 5
    assert allowed["woody_fallback_allowed"] is True


def test_train_field_model_reports_plausibility_without_filtering(tmp_path):
    frame = _feature_table()
    frame.loc[frame.index[-1], "agb_mg_ha"] = 1944.75
    csv = tmp_path / "features_plaus.csv"
    frame.to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "plaus", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    assert result["n"] == 30
    assert result["n_plausibility_flagged"] == 1


def test_train_field_records_history_window_and_contract_parity(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "hist", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    assert result["history_window"]["start"] == 2007
    bundle = joblib.load(tmp_path / "hist.joblib")
    assert bundle["metadata"]["history_window"]["start"] == 2007
    assert bundle["contract"]["history_window"]["start"] == 2007
    assert bundle["contract"]["history_window"]["protocol"] == "map_history_start_2007"


def test_train_field_by_class_reports_all_classes_with_status(tmp_path):
    frame = _feature_table()
    frame.loc[frame.index[-2:], "mapbiomas_class"] = 4   # n=2 < 3
    frame.loc[frame.index[-1], "mapbiomas_class"] = 6   # n=1 < 3
    csv = tmp_path / "features_classes.csv"
    frame.to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "classes", block_size_m=100_000, buffer_m=20_000,
        n_estimators=50, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    by_class = {row["mapbiomas_class"]: row for row in result["by_class"]}
    assert set(by_class) == {3, 4, 6}
    assert by_class[3]["metrics_status"] == "ok"
    assert by_class[4]["n"] == 1
    assert by_class[4]["metrics_status"] == "not_reported_n_lt_3"
    assert "rmse" not in by_class[4]
    assert by_class[6]["n"] == 1
    assert by_class[6]["metrics_status"] == "not_reported_n_lt_3"
    assert "reason" in by_class[6]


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


def test_train_field_model_canonical_domain_filters_and_records_support(tmp_path):
    frame = _feature_table()
    frame.loc[frame.index[:3], "mapbiomas_class"] = 33  # não vegetação
    csv = tmp_path / "features.csv"
    frame.to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=20, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    assert result["n"] == 27
    assert result["dropped_outside_domain"] == 3
    assert result["domain_classes"] == list(canonical_domain_classes())
    assert result["domain_kind"] == "canonical"
    assert result["domain_applied"] is True
    assert result["supported_classes"] == [3]
    assert 15 in result["unsupported_domain_classes"]
    bundle = joblib.load(tmp_path / "model.joblib")
    contract = bundle["contract"]
    assert contract["domain_classes"] == list(canonical_domain_classes())
    assert contract["domain_kind"] == "canonical"
    assert contract["supported_classes"] == [3]


def test_train_field_model_explicit_override_is_reduced(tmp_path):
    frame = _feature_table()
    frame.loc[frame.index[:3], "mapbiomas_class"] = 15  # pastagem
    frame.loc[frame.index[3:6], "mapbiomas_class"] = 4
    csv = tmp_path / "features.csv"
    frame.to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=20, min_samples_leaf=1, min_test=3, use_categoricals=False,
        domain_classes=(3, 4),
    )
    assert result["n"] == 27
    assert result["dropped_outside_domain"] == 3
    assert result["domain_classes"] == [3, 4]
    assert result["domain_kind"] == "reduced"
    assert result["supported_classes"] == [3, 4]
    assert result["unsupported_domain_classes"] == []
    contract = joblib.load(tmp_path / "model.joblib")["contract"]
    assert contract["domain_classes"] == [3, 4]
    assert contract["domain_kind"] == "reduced"
    assert contract["supported_classes"] == [3, 4]


def test_train_field_model_requires_mapbiomas_class_fail_closed(tmp_path):
    frame = _feature_table().drop(columns="mapbiomas_class")
    csv = tmp_path / "features.csv"
    frame.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="mapbiomas_class"):
        train_field_model(
            csv, tmp_path / "model", n_estimators=10, min_test=3,
            use_categoricals=False,
        )


def test_train_field_model_empty_domain_is_explicit_diagnostic(tmp_path):
    frame = _feature_table().drop(columns="mapbiomas_class")
    csv = tmp_path / "features.csv"
    frame.to_csv(csv, index=False)
    result = train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=20, min_samples_leaf=1, min_test=3, use_categoricals=False,
        domain_classes=(), allow_empty_domain=True,
    )
    assert result["n"] == 30
    assert result["domain_classes"] is None
    assert result["domain_kind"] == "empty_override"
    assert result["domain_applied"] is False
    assert result["allow_empty_domain"] is True
    contract = joblib.load(tmp_path / "model.joblib")["contract"]
    assert contract["domain_classes"] is None
    assert contract["domain_kind"] == "empty_override"


def test_predict_field_model_unsupported_class_flag(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=20, min_samples_leaf=1, min_test=3, use_categoricals=False,
        domain_classes=(3, 4),
    )
    frame = _feature_table()
    frame.loc[0, "mapbiomas_class"] = 4     # no domínio, mas sem suporte no treino
    frame.loc[1, "mapbiomas_class"] = 15    # fora do domínio (3,4)
    frame.loc[2, "mapbiomas_class"] = np.nan  # NoData de classe
    out = tmp_path / "preds.csv"
    summary = predict_field_model(tmp_path / "model.joblib", frame, out)
    d = pd.read_csv(out)
    assert bool(d.loc[0, "unsupported_class_flag"]) is True
    assert bool(d.loc[0, "outside_domain_flag"]) is False
    assert bool(d.loc[0, "nodata_flag"]) is False
    assert np.isfinite(d.loc[0, "pred"])
    assert bool(d.loc[1, "outside_domain_flag"]) is True
    assert bool(d.loc[1, "unsupported_class_flag"]) is False
    assert np.isnan(d.loc[1, "pred"])
    assert bool(d.loc[2, "nodata_flag"]) is True
    assert bool(d.loc[2, "outside_domain_flag"]) is False
    assert bool(d.loc[2, "unsupported_class_flag"]) is False
    assert np.isnan(d.loc[2, "pred"])
    assert summary["n_unsupported_class"] == 1
    assert summary["domain_kind"] == "reduced"
    assert summary["supported_classes"] == [3]
    assert summary["n_outside_domain"] == 1


def test_predict_field_model_requires_mapbiomas_class_fail_closed(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=20, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    bundle = joblib.load(tmp_path / "model.joblib")
    bundle["features"] = [f for f in bundle["features"] if f != "mapbiomas_class"]
    model_path = tmp_path / "model_noclass_feature.joblib"
    joblib.dump(bundle, model_path)
    frame = _feature_table().drop(columns="mapbiomas_class")
    with pytest.raises(ValueError, match="mapbiomas_class"):
        predict_field_model(model_path, frame)


def test_predict_field_model_legacy_contract_strict_and_diagnostic(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    train_field_model(
        csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
        n_estimators=20, min_samples_leaf=1, min_test=3, use_categoricals=False,
    )
    bundle = joblib.load(tmp_path / "model.joblib")
    bundle["contract"] = {"version": 1, "prediction_clip": [0.0, 600.0]}
    legacy_path = tmp_path / "legacy.joblib"
    joblib.dump(bundle, legacy_path)
    with pytest.raises(ValueError, match="fail-closed"):
        predict_field_model(legacy_path, csv)
    frame = _feature_table()
    frame.loc[0, "mapbiomas_class"] = 15  # legado não converte para canônico
    summary = predict_field_model(
        legacy_path, frame, tmp_path / "legacy_preds.csv",
        allow_legacy_contract=True,
    )
    assert summary["legacy_contract"] is True
    assert summary["domain_kind"] == "legacy_missing"
    assert summary["domain_classes"] is None
    assert summary["n_outside_domain"] == 0
    assert summary["n_pred"] == 30
    preds = pd.read_csv(tmp_path / "legacy_preds.csv")
    assert not preds["outside_domain_flag"].any()
