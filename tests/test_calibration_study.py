import numpy as np
import pandas as pd

from biomass_model.calibration_study import (
    _evaluate_candidate,
    run_calibration_study,
)


def _fixture(n=40):
    rows = []
    for i in range(n):
        source = "A" if i < n // 2 else "B"
        biome = "Cerrado" if i % 2 else "Amazonia"
        block = i // 10
        lon = -50.0 + block * 2.0 + (i % 10) * 0.01
        lat = -15.0 + (i % 10) * 0.01
        s2_ndvi = 0.3 + 0.4 * (i % 10) / 10.0
        agb = 20.0 + 180.0 * s2_ndvi + (5.0 if source == "B" else 0.0)
        rows.append({
            "lon": lon, "lat": lat, "source": source, "biome": biome,
            "mapbiomas_class": 3 if i % 3 else 4,
            "s2_ndvi": s2_ndvi,
            "s2_red": 0.1 + 0.01 * (i % 5),
            "clim_precip_annual_mm": 1200 + i,
            "agb_total_mg_ha": agb,
        })
    return pd.DataFrame(rows)


def test_calibration_study_report_structure_and_oof_coverage(tmp_path):
    csv = tmp_path / "ready.csv"
    _fixture().to_csv(csv, index=False)
    report = run_calibration_study(
        csv, out_json=tmp_path / "report.json",
        candidates=("baseline", "log_target", "linear_calibration"),
        fold_schemes=("spatial", "loso"), n_estimators=5,
    )
    assert report["schema_version"] == "calibration_study_v1"
    assert report["n"] == 40
    for scheme in ("spatial", "loso"):
        assert scheme in report["fold_schemes"]
        for name in ("baseline", "log_target", "linear_calibration"):
            item = report["fold_schemes"][scheme]["candidates"][name]
            assert item["oof_coverage"] == 1.0
            overall = item["overall"]
            for key in ("slope", "intercept", "sd_ratio", "bias", "rmse",
                        "mae", "r2", "ic90_coverage", "ic90_width"):
                assert key in overall
            assert item["by_range"]
            assert item["by_decile"]
            assert item["by_class"]
            assert item["by_fold"]
            assert item["leakage_checks"]["train_test_disjoint"] is True
            assert item["leakage_checks"]["test_target_not_used"] is True
    assert (tmp_path / "report.json").exists()


def test_calibration_does_not_use_test_target(tmp_path):
    frame = _fixture(30)
    folds = [{"train_idx": np.arange(0, 24), "test_idx": np.arange(24, 30)}]
    base = _evaluate_candidate(
        frame, folds, target_col="agb_total_mg_ha",
        candidate="linear_calibration", seed=7, n_estimators=5,
        return_predictions=True,
    )
    changed = frame.copy()
    changed.loc[24:, "agb_total_mg_ha"] = 9999.0
    other = _evaluate_candidate(
        changed, folds, target_col="agb_total_mg_ha",
        candidate="linear_calibration", seed=7, n_estimators=5,
        return_predictions=True,
    )
    assert base["overall"]["n"] == 6
    assert other["overall"]["n"] == 6
    assert base["oof_coverage"] == 6 / 30
    assert np.allclose(np.asarray(base["predictions"])[24:],
                       np.asarray(other["predictions"])[24:])
    assert base["folds"][0]["features_basis"] == "train_only"
    assert base["folds"][0]["n_train"] == 24
    assert base["folds"][0]["n_test"] == 6
