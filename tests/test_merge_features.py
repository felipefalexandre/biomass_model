import numpy as np
import pandas as pd
import pytest

from biomass_model.datasets.merge import add_multi_year_features, annual_climate_features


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


def test_annual_climate_features_causal_baseline_ignores_future():
    idx = pd.date_range("2000-01-01", "2005-12-31", freq="D")
    base = pd.Series(1.0, index=idx)
    for year, value in zip(range(2000, 2006), [1, 2, 3, 4, 5, 6]):
        base[base.index.year == year] = value
    future = base.copy()
    future[future.index.year >= 2004] = 100.0

    def anomaly(series, **kwargs):
        out = annual_climate_features(series, start_year=2003, end_year=2003, **kwargs)
        return out.iloc[0]["clim_precip_anom_mm"]

    # causal: baseline 2000-2002; mudar 2004-2005 nao altera 2003
    assert anomaly(base, causal_years=3) == pytest.approx(
        anomaly(future, causal_years=3))
    # janela fixa: 2004-2005 futuros entram na baseline e alteram a anomalia
    assert anomaly(base, baseline=(2000, 2005)) != pytest.approx(
        anomaly(future, baseline=(2000, 2005)))


def test_add_multi_year_features_trailing_window():
    annual = pd.DataFrame({
        "observation_id": ["a"] * 6,
        "year": [2000, 2001, 2002, 2003, 2004, 2005],
        "clim_precip_annual_mm": [100, 90, 80, 110, 120, 70],
        "clim_precip_anom_mm": [-10, -20, -30, 0, 10, -40],
        "clim_precip_anom_frac": [-0.1, -0.2, -0.3, 0.0, 0.1, -0.4],
        "clim_precip_dry_anom_mm": [0, 0, 0, 0, 0, 0],
    })
    out = add_multi_year_features(annual, windows=(3,))
    row = out[out.year == 2005].iloc[0]
    assert np.isclose(row["clim_anom_3y_mm"], 0 + 10 - 40)
    assert np.isclose(row["clim_dry_years_3y"], 1)
    assert np.isclose(row["clim_precip_3y_mean_mm"], (110 + 120 + 70) / 3)
    assert np.isclose(row["clim_anom_3y_frac"], (0 + 0.1 - 0.4) / 3)
    assert row["clim_consec_dry_years"] == 1
    early = out[out.year == 2001].iloc[0]
    assert np.isnan(early["clim_anom_3y_mm"])


def test_annual_climate_features_requires_valid_days():
    idx = pd.date_range("2000-01-01", "2000-12-31", freq="D")
    s = pd.Series(2.0, index=idx)
    s.iloc[:100] = np.nan  # 266 dias validos < 300
    out = annual_climate_features(s, baseline=(2000, 2000), start_year=2000, end_year=2000)
    assert np.isnan(out.iloc[0]["clim_precip_annual_mm"])
