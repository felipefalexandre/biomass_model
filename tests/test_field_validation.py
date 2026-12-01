import numpy as np
import pandas as pd

from biomass_model.field_validation import run_field_validation


def _trees(tmp_path, *, with_area=True, with_height=True):
    rows = [
        {"plot_id": "P1", "dap_cm": 20.0, "height_m": 15.0,
         "wd_g_cm3": 0.6, "area_ha": 0.1, "date": "2020-01-01",
         "lon": -50.0, "lat": -10.0},
        {"plot_id": "P1", "dap_cm": 30.0, "height_m": 18.0,
         "wd_g_cm3": 0.6, "area_ha": 0.1, "date": "2020-01-01",
         "lon": -50.0, "lat": -10.0},
        {"plot_id": "P2", "dap_cm": 25.0, "height_m": 16.0,
         "wd_g_cm3": 0.6, "area_ha": 0.1, "date": "2020-01-01",
         "lon": -50.1, "lat": -10.1},
    ]
    frame = pd.DataFrame(rows)
    if not with_area:
        frame = frame.drop(columns=["area_ha"])
    if not with_height:
        frame = frame.drop(columns=["height_m"])
    path = tmp_path / "trees.csv"
    frame.to_csv(path, index=False)
    return path


def test_field_validation_with_area_and_coordinates(tmp_path):
    path = _trees(tmp_path)
    out = tmp_path / "rainfor"
    report = run_field_validation(
        path, out, equation="AGB_Chave_2014", plot_col="plot_id",
        dap_col="dap_cm", height_col="height_m", wd_col="wd_g_cm3",
        area_col="area_ha", date_col="date", lon_col="lon", lat_col="lat",
        coord_decimals=2, min_dap_cm=5.0,
    )
    assert report["n_trees"] == 3
    assert report["n_trees_valid"] == 3
    assert report["n_plots"] == 2
    assert report["density_available"] is True
    assert report["evidence_tier"] == "T2"
    assert report["spatial_use_30m"] == "aggregate"
    assert report["spatial_use_1km"] == "buffer"

    trees = pd.read_csv(report["trees_out"])
    assert "lon" not in trees.columns and "lat" not in trees.columns
    assert set(trees["support_type"]) == {"tree"}
    assert set(trees["spatial_use"]) == {"no_location"}
    assert (trees["agb_mg"] > 0).all()

    plots = pd.read_csv(report["plots_out"])
    assert set(plots["support_type"]) == {"plot"}
    assert np.isfinite(plots["agb_mg_ha"]).all()
    assert set(plots["evidence_tier"]) == {"T2"}


def test_field_validation_without_area_has_no_density(tmp_path):
    path = _trees(tmp_path, with_area=False)
    out = tmp_path / "sem_area"
    report = run_field_validation(
        path, out, equation="AGB_Chave_2005_moist", plot_col="plot_id",
        dap_col="dap_cm", min_dap_cm=5.0,
    )
    assert report["density_available"] is False
    assert report["evidence_tier"] == "T3"
    assert "agb_total_mg" in report
    assert "agb_mg_ha" not in report
    plots = pd.read_csv(report["plots_out"])
    assert plots["agb_mg_ha"].isna().all()
    assert set(plots["fit_for_use"]) == {"equation"}


def test_missing_height_is_flagged_not_imputed(tmp_path):
    path = _trees(tmp_path, with_height=False)
    out = tmp_path / "sem_altura"
    report = run_field_validation(
        path, out, equation="AGB_Chave_2014", plot_col="plot_id",
        dap_col="dap_cm", wd_col="wd_g_cm3", area_col="area_ha",
        min_dap_cm=5.0,
    )
    assert report["n_trees_valid"] == 0
    assert report["status_counts"].get("altura_ausente") == 3
    trees = pd.read_csv(report["trees_out"])
    assert trees["agb_mg"].isna().all()
    assert (trees["agb_status"] == "altura_ausente").all()


def test_comparison_with_predictions(tmp_path):
    path = _trees(tmp_path)
    pred = tmp_path / "pred.csv"
    pd.DataFrame({"plot_id": ["P1", "P2"], "pred": [10.0, 12.0]}).to_csv(
        pred, index=False
    )
    report = run_field_validation(
        path, tmp_path / "comp", equation="AGB_Chave_2014",
        plot_col="plot_id", dap_col="dap_cm", height_col="height_m",
        wd_col="wd_g_cm3", area_col="area_ha", predictions=pred,
    )
    assert report["comparison"]["n"] == 2
    assert np.isfinite(report["comparison"]["rmse"])
