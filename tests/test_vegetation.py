import numpy as np
import pandas as pd
import pytest

from biomass_model.vegetation import temporal_summary, year_from_path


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
