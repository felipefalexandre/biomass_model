import numpy as np
import pandas as pd
import pytest

from biomass_model.vegetation import (
    temporal_summary,
    trajectory_features,
    year_from_path,
    year_window,
)


def test_temporal_summary_trend_and_change():
    annual = pd.DataFrame({
        "ndvi_2019": [0.6], "ndvi_2020": [0.7], "ndvi_2021": [0.8],
    })
    out = temporal_summary(annual, [2019, 2020, 2021])
    assert out.loc[0, "veg_ndvi_mean"] == pytest.approx(0.7)
    assert out.loc[0, "veg_ndvi_trend"] == pytest.approx(0.1)
    assert out.loc[0, "veg_ndvi_change"] == pytest.approx(0.2)
    assert out.loc[0, "veg_ndvi_n_years"] == 3


def test_temporal_summary_handles_gaps():
    annual = pd.DataFrame({"ndvi_2019": [0.5], "ndvi_2020": [np.nan], "ndvi_2021": [0.9]})
    out = temporal_summary(annual, [2019, 2020, 2021])
    assert out.loc[0, "veg_ndvi_n_years"] == 2
    assert out.loc[0, "veg_ndvi_trend"] == pytest.approx(0.2)


def test_year_from_path():
    assert year_from_path("s2_annual_par_2023.tif") == 2023
    assert year_from_path("s2_annual_par2018_5km.tif") == 2018


def test_year_window_splits_past_and_future():
    past, future = year_window(2018, past=2, future=2)
    assert past == [2016, 2017, 2018]
    assert future == [2019, 2020]


def test_trajectory_features_separate_past_and_future():
    annual = pd.DataFrame({
        "ndvi_2016": [0.4], "ndvi_2017": [0.5], "ndvi_2018": [0.6],
        "ndvi_2019": [0.3], "ndvi_2020": [0.2],
    })
    out = trajectory_features(annual, 2018, past=2, future=2)
    assert out.loc[0, "veg_ndvi_past_mean"] == pytest.approx(0.5)
    assert out.loc[0, "veg_ndvi_future_mean"] == pytest.approx(0.25)
    assert out.loc[0, "veg_ndvi_future_minus_past"] == pytest.approx(-0.25)
    assert out.loc[0, "veg_ndvi_past_n_years"] == 3
    assert out.loc[0, "veg_ndvi_future_n_years"] == 2


def test_trajectory_features_without_future():
    annual = pd.DataFrame({"ndvi_2018": [0.6], "ndvi_2019": [0.3]})
    out = trajectory_features(annual, 2018, past=1, future=2, include_future=False)
    assert "veg_ndvi_past_mean" in out.columns
    assert not any("future" in c for c in out.columns)
