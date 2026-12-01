import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from biomass_model.validation_base import _year_date, build_validation_base


def test_year_date_extracts_first_year():
    assert _year_date("1988-1989") == "1988-01-01"
    assert _year_date("Mar/Apr- 2008") == "2008-01-01"
    assert _year_date(None) == ""
    assert _year_date("sem data") == ""


def test_build_validation_base_from_ceda(tmp_path):
    ceda = tmp_path / "ceda.shp"
    frame = gpd.GeoDataFrame(
        {"Plot_ID": ["P1", "P2"], "AGB": [100.0, 150.0]},
        geometry=[
            box(-60.001, -3.001, -60.000, -3.000),
            box(-60.002, -3.002, -60.001, -3.001),
        ],
        crs="EPSG:4326",
    )
    frame.to_file(ceda)
    report = build_validation_base(
        ceda=ceda, out_dir=tmp_path / "base", map_year=None,
    )
    assert report["n"] == 2
    assert report["by_level"] == {"conditional": 2}
    assert report["temporal_checked"] is False
    table = pd.read_csv(tmp_path / "base" / "validation_base_all.csv")
    assert set(table["source_group"]) == {"CEDA_MANAUS"}
    assert set(table["ceos_level"]) == {"conditional"}
    assert table["independent"].astype(str).str.lower().eq("true").all()
