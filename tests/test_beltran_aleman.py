import numpy as np
import pandas as pd
import pytest

from biomass_model.allometry import chave2005
from biomass_model.allometry.execution import chave2005_moist, palm_agb
from biomass_model.inventory.beltran_aleman import (
    FOREST_TYPES,
    build_beltran_aleman,
    prepare_beltran_frame,
)


def _raw_fixture():
    cols = [
        "treeID", "taxonomic_group", "family", "species", "forest_type",
        "altitude_m", "soil_class", "flooding_periodicity",
        "census_1_date", "POM_1", "diameter_1_cm",
        "census_2_date", "POM_2", "diameter_2_cm",
        "census_3_date", "POM_3", "diameter_3_cm", "height_3_m",
    ]
    rows = []
    for i, (forest_type, group, dap, height) in enumerate([
        ("Open-canopy rainforest on nonflooding lowlands (Ab)+submontane (As)", "tree", 20.0, 20.0),
        ("Open-canopy rainforest on nonflooding lowlands (Ab)+submontane (As)", "palm", 15.0, "no estimate"),
        ("Contact between campinarana and rainforesf (LO)", "tree", 10.0, "no estimate"),
        ("Forested+Treed shade-loving (La+Ld)", "tree", np.nan, "no estimate"),
    ], start=1):
        rows.append({
            "treeID": float(i), "taxonomic_group": group,
            "family": "Indet", "species": "Indet",
            "forest_type": forest_type, "altitude_m": 40.0,
            "soil_class": "Yellow Ultisols", "flooding_periodicity": "no flooding",
            "census_1_date": "2016-06-16", "POM_1": 1300, "diameter_1_cm": 12.0,
            "census_2_date": "2017-05-05", "POM_2": 1300, "diameter_2_cm": 12.0,
            "census_3_date": "2018-05-23", "POM_3": 1300,
            "diameter_3_cm": dap, "height_3_m": height,
        })
    return pd.DataFrame(rows, columns=cols)


def _wd_csv(tmp_path):
    path = tmp_path / "wd.csv"
    pd.DataFrame([
        {"taxon": "__global__", "rank": "global", "n": 100,
         "wd_mean_g_cm3": 0.613, "wd_sd_g_cm3": 0.1},
    ]).to_csv(path, index=False)
    return path


def test_prepare_beltran_frame_maps_plots_areas_and_numeric_fields(tmp_path):
    prepared = prepare_beltran_frame(_raw_fixture())
    assert prepared["plot_id"].tolist() == ["PSM-01", "PSM-01", "PSM-02", "PSM-03"]
    assert prepared["area_ha"].tolist() == [
        FOREST_TYPES["Open-canopy rainforest on nonflooding lowlands (Ab)+submontane (As)"]["area_ha"],
        FOREST_TYPES["Open-canopy rainforest on nonflooding lowlands (Ab)+submontane (As)"]["area_ha"],
        0.334, 0.192,
    ]
    assert prepared.loc[2, "height_m"] != prepared.loc[2, "height_m"]  # NaN
    assert prepared.loc[3, "dap_cm"] != prepared.loc[3, "dap_cm"]  # NaN
    bad = _raw_fixture()
    bad.loc[0, "forest_type"] = "desconhecido"
    with pytest.raises(ValueError, match="forest_type"):
        prepare_beltran_frame(bad)


def test_build_beltran_aleman_is_tree_reproducible_no_location_and_canonical(tmp_path):
    prepared = prepare_beltran_frame(_raw_fixture())
    result = build_beltran_aleman(
        prepared, tree_file_sha256="a" * 64, wd_path=_wd_csv(tmp_path),
    )
    assert result["metadata"]["tree_reproducible"] is True
    assert result["metadata"]["schema_version"] == "tree_source_v1"
    obs = result["observations"]
    assert len(obs) == 3
    assert set(obs["source"]) == {"BELTRAN_ALEMAN_2021"}
    assert set(obs["spatial_use"]) == {"no_location"}
    assert set(obs["support_type"]) == {"plot"}
    assert obs["geometry_wkt"].str.strip().eq("").all()
    assert obs["lon"].isna().all() and obs["lat"].isna().all()
    assert set(obs["evidence_tier"]) == {"T3"}
    assert set(obs["fit_for_use"]) == {"equation"}
    psm1 = obs.set_index("site").loc["PSM-01"]
    expected = (chave2005_moist(20.0) + palm_agb(15.0)) / 0.530
    assert psm1["agb_mg_ha"] == pytest.approx(expected)
    assert result["summary"]["n_records"] == 4
    assert result["summary"]["n_valid"] == 3
    assert result["summary"]["n_invalid"] == 1
    assert result["summary"]["n_height_measured"] == 1
    with pytest.raises(ValueError, match="bloqueada"):
        build_beltran_aleman(prepared, tree_file_sha256="xyz", wd_path=_wd_csv(tmp_path))
