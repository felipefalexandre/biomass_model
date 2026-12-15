import numpy as np
import pandas as pd

from biomass_model.applicability.aoa import characterize_aoa
from biomass_model.uncertainty.conformal import (
    conformal_quantile_finite,
    cv_plus,
    grouped_conformal,
    jackknife_plus,
)


def _prediction_frame():
    rows = []
    for fold, biome in ((0, "Cerrado"), (1, "Cerrado"), (2, "Amazonia"), (3, "Amazonia")):
        for i in range(6):
            y = 20.0 + 15.0 * i + fold
            error = 2.0 if i % 2 else -2.0
            rows.append({
                "fold": fold, "biome": biome, "source": "S1",
                "fitofisionomia_group": "savanna" if biome == "Cerrado" else "forest",
                "agb_mg_ha": y, "pred": y + error,
            })
    return pd.DataFrame(rows)


def test_cv_plus_and_jackknife_plus_coverage_by_group():
    df, summary = cv_plus(_prediction_frame(), coverage=0.80)
    assert {"lo", "hi", "conformal_q"} <= set(df.columns)
    assert summary["overall"]["method"] == "cv_plus"
    assert summary["overall"]["n"] == 24
    assert 0.0 <= summary["overall"]["coverage"] <= 1.0
    assert summary["by_fold"]
    assert any(g["group"] == "Cerrado" for g in summary["by_group"])
    assert summary["finite_sample"] is True

    jdf, jsummary = jackknife_plus(_prediction_frame(), coverage=0.80)
    assert jsummary["overall"]["method"] == "jackknife_plus"
    assert jsummary["overall"]["n"] == 24
    assert (jdf["hi"] >= jdf["lo"]).all()
    assert conformal_quantile_finite([1, 2, 3], 0.8) == 3


def test_grouped_conformal_reports_by_fold_group_and_fallback_flag():
    df, summary = grouped_conformal(
        _prediction_frame(), group_col="biome", coverage=0.80,
        min_calibration=5,
    )
    assert summary["overall"]["method"] == "grouped_conformal"
    assert summary["overall"]["n"] == 24
    assert summary["by_fold_group"]
    assert all("fallback" in row for row in summary["by_fold_group"])
    assert any(g["group"] == "Amazonia" and g["n"] == 12
               for g in summary["by_group"])
    assert "conformal_group" in df.columns


def test_characterize_aoa_inside_outside_and_missing_errors_not_zero():
    dist = np.array([0.1, 0.2, 2.0, 3.0])
    inside = np.array([True, True, False, False])
    errors = np.array([1.0, 2.0, 10.0, 20.0])
    groups = np.array(["Cerrado", "Cerrado", "Amazonia", "Amazonia"])
    out = characterize_aoa(dist, inside, errors=errors, groups=groups,
                           threshold=1.0)
    assert out["coverage_fraction"] == 0.5
    assert out["n_inside"] == 2
    assert out["n_outside"] == 2
    assert out["error_inside_mean_abs"] == 1.5
    assert out["error_outside_mean_abs"] == 15.0
    assert out["error_ratio_outside_inside"] == 10.0
    assert {g["group"] for g in out["by_group"]} == {"Cerrado", "Amazonia"}
    assert any("R-06" in item for item in out["limitations"])

    out_no_err = characterize_aoa(dist, inside)
    assert out_no_err["error_inside_mean_abs"] is None
    assert out_no_err["error_outside_mean_abs"] is None
    assert out_no_err["error_ratio_outside_inside"] is None
