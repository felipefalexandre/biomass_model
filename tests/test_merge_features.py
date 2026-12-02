import numpy as np
import pandas as pd

from biomass_model.datasets.merge import annual_climate_features


def test_annual_climate_features_basic():
    idx = pd.date_range("2000-01-01", "2002-12-31", freq="D")
    s = pd.Series(10.0, index=idx)
    out = annual_climate_features(
        s, baseline=(2000, 2001), start_year=2000, end_year=2002,
        dry_months=(6, 7, 8, 9, 10),
    )
    row = out[out.year == 2001].iloc[0]
    assert abs(row["clim_precip_annual_mm"] - 3650) < 1
    # Jun-Oct 2001 = 30+31+31+30+31 = 153 dias * 10 mm = 1530 mm
    assert abs(row["clim_precip_dry_mm"] - 1530) < 1
    # baseline 2000-2001 = (3660+3650)/2 = 3655 -> anomalia -5
    assert abs(row["clim_precip_anom_mm"] + 5) < 1
    assert row["clim_dry_months"] == 0


def test_annual_climate_features_requires_valid_days():
    idx = pd.date_range("2000-01-01", "2000-12-31", freq="D")
    s = pd.Series(2.0, index=idx)
    s.iloc[:100] = np.nan  # 266 dias validos < 300
    out = annual_climate_features(s, baseline=(2000, 2000), start_year=2000, end_year=2000)
    assert np.isnan(out.iloc[0]["clim_precip_annual_mm"])
