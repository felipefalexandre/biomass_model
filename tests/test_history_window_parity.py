import inspect

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin

from biomass_model.features import HISTORY_START_DEFAULT, build_training_table
from biomass_model.inference.map import _mb_history
from biomass_model.land_context import history_trajectory_features


def test_history_start_default_aligned_between_training_and_map(tmp_path):
    assert HISTORY_START_DEFAULT == 2007
    signature = inspect.signature(build_training_table)
    assert signature.parameters["history_start"].default == HISTORY_START_DEFAULT
    map_signature = inspect.signature(_mb_history)
    assert map_signature.parameters["start"].default == HISTORY_START_DEFAULT

    mb = tmp_path / "mb"
    mb.mkdir()
    profile = dict(driver="GTiff", width=2, height=2, count=1, dtype="uint8",
                   crs="EPSG:3857", transform=from_origin(0, 60, 30, 30), nodata=0)
    years = list(range(2007, 2013))
    series = []
    for i, year in enumerate(years):
        values = np.full((2, 2), 3 if i < 3 else 4, dtype="uint8")
        with rasterio.open(mb / f"mapbiomas_col11_{year}.tif", "w", **profile) as dst:
            dst.write(values, 1)
        series.append(values)
    to_wgs = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    x, y = to_wgs.transform(30.0, 30.0)
    lon = np.array([x])
    lat = np.array([y])
    map_features = _mb_history(mb, lon, lat, start=HISTORY_START_DEFAULT,
                               end=2012, current_year=2013)
    direct = history_trajectory_features(
        np.stack([s.ravel() for s in series]), years, current_year=2013,
    )
    for key in ("mb_forest_frac", "mb_domain_frac", "mb_vegetation_frac"):
        assert np.allclose(map_features[key], direct[key])
    assert map_features["mb_history_years"][0] == len(years)
    assert map_features["mb_changes"][0] == 1
