import numpy as np
import pandas as pd

from biomass_model.structure import chm_metrics, gedi_metrics_at_points


def test_chm_metrics_basic():
    chm = np.array([0.0, 0.0, 5.0, 10.0, 20.0, np.nan])
    m = chm_metrics(chm, height_threshold=2.0)
    assert m["n"] == 5
    assert m["cover"] == 0.6
    assert m["gap_fraction"] == 0.4
    assert m["height_p50"] == 5.0
    assert m["height_max"] == 20.0


def test_chm_metrics_empty():
    m = chm_metrics(np.array([np.nan, np.nan]))
    assert m["n"] == 0
    assert np.isnan(m["cover"])


def test_gedi_metrics_at_points_radius():
    gedi = pd.DataFrame({
        "lon_lowestmode": [-47.52, -47.52, -50.0],
        "lat_lowestmode": [-3.31, -3.31, -3.31],
        "cover": [80.0, 60.0, 10.0],
        "rh98": [25.0, 20.0, 5.0],
    })
    points = pd.DataFrame({"lon": [-47.52], "lat": [-3.31]})
    out = gedi_metrics_at_points(gedi, points, radius_m=50.0, metrics=("cover", "rh98"))
    assert out.loc[0, "n_footprints"] == 2
    assert out.loc[0, "cover_mean"] == 70.0
    assert out.loc[0, "rh98_mean"] == 22.5


def test_clean_gedi_l2_fill_and_units():
    from biomass_model.structure import clean_gedi_l2

    table = pd.DataFrame({"cover": [0.8, -9999.0], "pai": [3.0, -9999.0],
                          "rh100": [1289.0, 500.0]})
    out = clean_gedi_l2(table)
    assert np.isnan(out.loc[1, "cover"])
    assert np.isnan(out.loc[1, "pai"])
    assert out.loc[0, "rh100"] == 12.89
    assert out.loc[1, "rh100"] == 5.0


def test_add_structure_ratios():
    from biomass_model.structure import add_structure_ratios

    table = pd.DataFrame({"rh98_mean": [20.0, 10.0], "rh50_mean": [10.0, 2.0],
                          "rh25_mean": [5.0, 1.0]})
    out = add_structure_ratios(table)
    assert out.loc[0, "rh50_ratio"] == 0.5
    assert out.loc[1, "rh50_ratio"] == 0.2
    assert out.loc[0, "rh25_ratio"] == 0.25
