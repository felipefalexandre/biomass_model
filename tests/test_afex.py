import numpy as np
import pandas as pd
import pytest

from biomass_model.allometry.execution import chave2005_moist
from biomass_model.inventory.afex import (
    PLOT_AREA_HA,
    build_afex_observations,
    prepare_afex_frame,
)


def _raw():
    cols = {
        "TAG": [1, 2, 3, 4],
        "Block": ["B1", "B1", "B2", "B2"],
        "Plot": ["P1", "P1", "P1", "P1"],
        "PlotID": ["B1P1", "B1P1", "B2P1", "B2P1"],
        "DBH_3": [20.0, 10.0, 30.0, 15.0],
        "OBS": [np.nan, np.nan, np.nan, "death"],
        "Family": ["Myrtaceae", "Fabaceae", "Moraceae", "Indet"],
        "Accepted_name": ["Eugenia", "Inga", "Naucleopsis", "Indet"],
        "Accepted_name.1": ["florida", "sp.", "caloneura", "Indet"],
        "Corrected names": ["Eugenia_florida", "Inga_sp", "Naucleopsis_caloneura", "Indet"],
        "Measurement date.3": ["12/05/2019", "12/05/2019", "12/05/2019", "13/05/2019"],
    }
    return pd.DataFrame(cols)


def _wd_csv(tmp_path):
    path = tmp_path / "wd.csv"
    pd.DataFrame([
        {"taxon": "__global__", "rank": "global", "n": 100,
         "wd_mean_g_cm3": 0.613, "wd_sd_g_cm3": 0.1},
    ]).to_csv(path, index=False)
    return path


def test_prepare_afex_frame_maps_plots_area_dates_and_numeric(tmp_path):
    prepared = prepare_afex_frame(_raw())
    assert prepared["plot_id"].tolist() == ["B1P1", "B1P1", "B2P1", "B2P1"]
    assert set(prepared["area_ha"]) == {PLOT_AREA_HA}
    assert prepared["reference_date"].iloc[0] == "2019-05-12"
    assert prepared["reference_date"].iloc[3] == "2019-05-13"
    assert prepared["obs_code"].tolist() == ["", "", "", "death"]
    assert prepared["dap_cm"].tolist() == [20.0, 10.0, 30.0, 15.0]


def test_build_afex_observations_tree_reproducible_no_location(tmp_path):
    prepared = prepare_afex_frame(_raw())
    result = build_afex_observations(
        prepared, tree_file_sha256="a" * 64, wd_path=_wd_csv(tmp_path),
    )
    assert result["metadata"]["tree_reproducible"] is True
    assert result["metadata"]["schema_version"] == "tree_source_v1"
    obs = result["observations"]
    assert len(obs) == 2
    assert set(obs["source"]) == {"AFEX_2021"}
    assert set(obs["spatial_use"]) == {"no_location"}
    assert set(obs["support_type"]) == {"plot"}
    assert obs["geometry_wkt"].str.strip().eq("").all()
    assert obs["lon"].isna().all() and obs["lat"].isna().all()
    assert set(obs["evidence_tier"]) == {"T3"}
    assert set(obs["fit_for_use"]) == {"equation"}
    b1 = obs.set_index("site").loc["B1P1"]
    expected = (chave2005_moist(20.0) + chave2005_moist(10.0)) / PLOT_AREA_HA
    assert b1["agb_mg_ha"] == pytest.approx(expected)
    # B2P1 has only one alive valid tree (30 cm); death excluded
    b2 = obs.set_index("site").loc["B2P1"]
    assert b2["agb_mg_ha"] == pytest.approx(chave2005_moist(30.0) / PLOT_AREA_HA)
    assert result["summary"]["n_records"] == 4
    assert result["summary"]["n_valid"] == 3
    assert result["summary"]["n_invalid"] == 1
    assert result["summary"]["n_plots"] == 2
    with pytest.raises(ValueError, match="bloqueada"):
        build_afex_observations(
            prepared, tree_file_sha256="xyz", wd_path=_wd_csv(tmp_path),
        )
