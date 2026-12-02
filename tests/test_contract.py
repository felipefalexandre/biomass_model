import numpy as np
import pandas as pd
import pytest

from biomass_model.contract import build_contract, check_features


def test_build_contract_sources_and_units():
    contract = build_contract(
        ["s2_ndvi", "mb_changes", "clim_precip_annual_mm", "elev", "cat_biome_Amazônia"],
        categorical_levels={"biome": ["Amazônia"]},
        domain_classes=(3, 4),
        prediction_clip=(0, 500),
    )
    assert contract["prediction_clip"] == [0.0, 500.0]
    by_name = {f["name"]: f for f in contract["features"]}
    assert by_name["s2_ndvi"]["source"].startswith("Sentinel-2")
    assert by_name["mb_changes"]["source"].startswith("MapBiomas")
    assert by_name["clim_precip_annual_mm"]["unit"] == "mm"
    assert by_name["elev"]["unit"] == "m"
    assert by_name["cat_biome_Amazônia"]["group"] == "categorical"


def test_check_features_missing_raises():
    frame = pd.DataFrame({"a": [1.0], "b": [2.0]})
    with pytest.raises(KeyError):
        check_features(frame, ["a", "c"], context="teste")


def test_check_features_nonfinite_mask():
    frame = pd.DataFrame({"a": [1.0, np.nan, 3.0], "b": [1.0, 2.0, 3.0]})
    X, finite, report = check_features(frame, ["a", "b"], context="teste")
    assert X.shape == (3, 2)
    assert finite.tolist() == [True, False, True]
    assert report["n_rows_nonfinite"] == 1
    assert report["nonfinite_features"] == ["a"]


def test_add_evi_matches_tabular_formula():
    from biomass_model.inference.map import _add_evi

    cells = pd.DataFrame({"s2_nir": [3721.3], "s2_red": [385.9], "s2_blue": [422.0]})
    out = _add_evi(cells)
    expected = 2.5 * (3721.3 - 385.9) / (3721.3 + 6 * 385.9 - 7.5 * 422.0 + 1)
    assert "s2_evi" in out.columns
    assert out.loc[0, "s2_evi"] == pytest.approx(expected, rel=1e-5)


def test_add_evi_requires_bands():
    from biomass_model.inference.map import _add_evi

    cells = pd.DataFrame({"s2_nir": [0.3], "s2_red": [0.1]})
    out = _add_evi(cells)
    assert "s2_evi" not in out.columns
