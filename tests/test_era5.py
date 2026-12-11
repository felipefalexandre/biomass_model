from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from biomass_model.feature_prep import build_era5_layer
from biomass_model.feature_store import FeatureStore
from biomass_model.features import CLIM_FIXED_WINDOW, era5_features, load_era5

YEARS = [2010, 2011, 2015, 2020]
VARS = ["t2m", "tp", "pev", "ssrd", "swvl1", "swvl2", "swvl3", "swvl4"]


def _make_era5(path: Path) -> Path:
    """NetCDF sintetico: t2m em Celsius = ano - 2000, grade 2x2, 12 meses."""
    from netCDF4 import Dataset, date2num

    path.parent.mkdir(parents=True, exist_ok=True)
    ds = Dataset(str(path), "w")
    ds.createDimension("time", None)
    ds.createDimension("latitude", 2)
    ds.createDimension("longitude", 2)
    times = pd.to_datetime([f"{y}-{m:02d}-01" for y in YEARS for m in range(1, 13)])
    tv = ds.createVariable("time", "f8", ("time",))
    tv.units = "hours since 2000-01-01 00:00:00"
    tv[:] = date2num(times.to_pydatetime(), tv.units)
    lat = ds.createVariable("latitude", "f8", ("latitude",))
    lat[:] = [0.0, -1.0]
    lon = ds.createVariable("longitude", "f8", ("longitude",))
    lon[:] = [-50.0, -49.0]
    year_index = {y: i for i, y in enumerate(YEARS)}
    for name in VARS:
        var = ds.createVariable(name, "f8", ("time", "latitude", "longitude"))
        data = np.empty((len(times), 2, 2))
        for i, ts in enumerate(times):
            if name == "t2m":
                value = 273.15 + (ts.year - 2000)
            elif name == "tp":
                value = 0.001
            else:
                value = 1.0
            data[i, :, :] = value
        var[:] = data
    ds.close()
    return path


@pytest.fixture()
def era5_nc(tmp_path):
    return load_era5(_make_era5(tmp_path / "era5.nc"))


def test_causal_climatology_excludes_current_and_future_years(era5_nc):
    dates = pd.Series(pd.to_datetime(["2020-07-01", "2015-07-01"]))
    out = era5_features(
        era5_nc, np.array([-50.0, -50.0]), np.array([0.0, 0.0]), dates,
        climatology="causal", clim_years=5,
    )
    # 2020: janela 2015-2019 -> so 2015 (15 C); 2015: janela 2010-2014 -> 2010/2011 (10,5 C)
    assert out.loc[0, "era5_t2m_clim"] == pytest.approx(15.0)
    assert out.loc[1, "era5_t2m_clim"] == pytest.approx(10.5)
    assert out.loc[0, "era5_t2m_c"] == pytest.approx(20.0)
    assert out.loc[1, "era5_t2m_c"] == pytest.approx(15.0)


def test_include_precip_flag_default_false(era5_nc):
    dates = pd.Series(pd.to_datetime(["2020-07-01"]))
    no_rain = era5_features(era5_nc, np.array([-50.0]), np.array([0.0]), dates)
    assert "era5_tp_mm_day" not in no_rain.columns
    assert "era5_precip_annual_mm" not in no_rain.columns
    with_rain = era5_features(
        era5_nc, np.array([-50.0]), np.array([0.0]), dates, include_precip=True)
    assert "era5_tp_mm_day" in with_rain.columns
    assert "era5_precip_annual_mm" in with_rain.columns


def test_fixed_climatology_keeps_legacy_window(era5_nc):
    dates = pd.Series(pd.to_datetime(["2015-07-01"]))
    out = era5_features(era5_nc, np.array([-50.0]), np.array([0.0]), dates,
                        climatology="fixed")
    assert CLIM_FIXED_WINDOW == (2019, 2024)
    # 2019-2024 -> so 2020 (20 C), apesar de a observacao ser de 2015.
    assert out.loc[0, "era5_t2m_clim"] == pytest.approx(20.0)


def test_missing_month_is_nan_instead_of_error(era5_nc):
    dates = pd.Series(pd.to_datetime(["2018-07-01"]))
    out = era5_features(era5_nc, np.array([-50.0]), np.array([0.0]), dates,
                        climatology="causal", clim_years=5)
    assert np.isnan(out.loc[0, "era5_t2m_c"])
    # climatologia 2013-2017 -> 2015 disponivel
    assert out.loc[0, "era5_t2m_clim"] == pytest.approx(15.0)


def test_build_era5_layer_aligns_feature_year_and_is_idempotent(tmp_path, era5_nc):
    store = FeatureStore(tmp_path / "area")
    obs = pd.DataFrame({
        "observation_id": ["a", "b", "c"],
        "lon": [-50.0, -50.0, -50.0],
        "lat": [0.0, 0.0, 0.0],
        "reference_date": ["2020-01-01", "2015-01-01", None],
        "biome": ["Cerrado", "Cerrado", "Cerrado"],
    })
    store.register_observations(obs)
    # "a" teve fallback de S2 para 2015; o ERA5 deve seguir o feature_year, nao 2020.
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"],
        "feature_year": [2015],
        "s2_ndvi": [0.5],
    }), version="test")

    nc = _make_era5(tmp_path / "era5.nc")
    res = build_era5_layer(store, nc, climatology="causal", clim_years=5)
    assert res["ok"] == 2
    assert res["dropped_without_year"] == 1

    layer = store.read_layer("era5").set_index("observation_id")
    assert set(layer.index) == {"a", "b"}
    assert layer.loc["a", "year_used_era5"] == 2015
    assert layer.loc["a", "era5_t2m_c"] == pytest.approx(15.0)
    assert layer.loc["a", "era5_t2m_clim"] == pytest.approx(10.5)

    res2 = build_era5_layer(store, nc)
    assert res2["todo"] == 0
    assert res2["ok"] == 0


def test_build_era5_layer_recomputes_when_static_year_changes(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(pd.DataFrame({
        "observation_id": ["a"], "lon": [-50.0], "lat": [0.0],
        "reference_date": ["2020-01-01"], "biome": ["Cerrado"],
    }))
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"], "feature_year": [2015], "s2_ndvi": [0.5],
    }), version="test")
    nc = _make_era5(tmp_path / "era5.nc")
    build_era5_layer(store, nc, climatology="causal", clim_years=5)

    # o lote de S2 chegou depois e mudou o feature_year para 2020
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"], "feature_year": [2020], "s2_ndvi": [0.4],
    }), version="test")
    res = build_era5_layer(store, nc, climatology="causal", clim_years=5)
    assert res["todo"] == 1
    layer = store.read_layer("era5").set_index("observation_id")
    assert layer.loc["a", "year_used_era5"] == 2020
    assert layer.loc["a", "era5_t2m_c"] == pytest.approx(20.0)
    assert layer.loc["a", "era5_t2m_clim"] == pytest.approx(15.0)
