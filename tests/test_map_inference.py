import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

from biomass_model.inference.map import _encode_categoricals, _ndfi_on_grid
from biomass_model.ndfi import S2_BANDS, S2_ENDMEMBERS


def test_encode_categoricals_derives_group_and_biome():
    cells = pd.DataFrame({"mapbiomas_class": [3.0, 4.0, 15.0]})
    levels = {"fitofisionomia_group": ["forest", "savanna"], "biome": ["Amazônia"]}
    out = _encode_categoricals(cells.copy(), levels)
    assert out["fitofisionomia_group"].tolist() == ["forest", "savanna", "unknown"]
    assert out["cat_fitofisionomia_group_forest"].tolist() == [1.0, 0.0, 0.0]
    assert out["cat_fitofisionomia_group_savanna"].tolist() == [0.0, 1.0, 0.0]
    assert out["cat_biome_Amazônia"].tolist() == [1.0, 1.0, 1.0]


def test_encode_categoricals_no_levels_is_noop():
    cells = pd.DataFrame({"mapbiomas_class": [3.0]})
    out = _encode_categoricals(cells.copy(), {})
    assert list(out.columns) == ["mapbiomas_class"]


def test_ndfi_on_grid_from_s2_bands(tmp_path):
    path = tmp_path / "s2.tif"
    profile = dict(driver="GTiff", width=4, height=4, count=6, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 40, 10, 10), nodata=np.nan)
    with rasterio.open(path, "w", **profile) as dst:
        for i, band in enumerate(S2_BANDS, start=1):
            dst.write(np.full((4, 4), S2_ENDMEMBERS[0][i - 1], dtype="float32"), i)
            dst.set_band_description(i, band)
    meta = {"h": 2, "w": 2, "transform": from_origin(0, 40, 20, 20), "crs": "EPSG:3857"}
    out = _ndfi_on_grid(path, meta)
    assert out.shape == (4,)
    assert np.nanmean(out) > 0.8


def test_ndfi_on_grid_single_band(tmp_path):
    path = tmp_path / "ndfi.tif"
    profile = dict(driver="GTiff", width=4, height=4, count=1, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 40, 10, 10), nodata=np.nan)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(np.full((4, 4), 0.3, dtype="float32"), 1)
    meta = {"h": 2, "w": 2, "transform": from_origin(0, 40, 20, 20), "crs": "EPSG:3857"}
    out = _ndfi_on_grid(path, meta)
    assert out.shape == (4,)
    assert np.allclose(out, 0.3)
