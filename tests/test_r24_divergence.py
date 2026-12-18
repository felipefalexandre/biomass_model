import numpy as np

from biomass_model.r24_divergence import compute_divergence_from_arrays


def _base_kwargs(ibge, mb, agb=None):
    agb = agb if agb is not None else np.full(len(ibge), 100.0)
    return {
        "agb_mg_ha": np.asarray(agb, dtype="float64"),
        "ibge_codes": np.asarray(ibge, dtype="int64"),
        "mapbiomas_codes": np.asarray(mb, dtype="int64"),
        "area_per_cell_ha": 0.09,
        "ibge_labels": {1: "Floresta", 2: "Pecuaria", 3: "Vegetacao Secundaria"},
        "ibge_groups": {1: "forest", 2: "anthropogenic", 3: "secondary"},
        "mapbiomas_class_group": {3: "forest", 15: "pasture", 39: "agriculture"},
    }


def test_divergence_known_fixture_percentages_and_flag():
    # IBGE: 50% forest, 25% pasture, 25% secondary; MapBiomas/substituto: 100% forest
    out = compute_divergence_from_arrays(**_base_kwargs(
        ibge=[1, 1, 2, 3], mb=[3, 3, 3, 3],
    ))
    assert out["n_eligible_cells"] == 4
    assert out["area_ha"] == 4 * 0.09
    ibge = {r["label"]: r for r in out["by_fitofisionomia_ibge"]}
    assert ibge["1:Floresta"]["area_fraction"] == 0.5
    assert ibge["2:Pecuaria"]["area_fraction"] == 0.25
    assert ibge["3:Vegetacao Secundaria"]["area_fraction"] == 0.25
    sub = {r["label"]: r for r in out["by_substitute_mapbiomas_groups"]}
    assert sub["forest"]["area_fraction"] == 1.0
    div = out["divergence"]
    assert div["threshold"] == 0.10
    assert div["area_tv_distance"] == 0.5
    assert div["stock_tv_distance"] == 0.5
    assert div["divergence_high"] is True
    assert div["flag"] == "divergence_high"
    assert "TV area=0.500" in div["reason"]


def test_divergence_low_fixture_not_flagged():
    # IBGE forest 100%, MapBiomas class 3 -> forest 100%: sem divergencia
    out = compute_divergence_from_arrays(**_base_kwargs(
        ibge=[1, 1, 1, 1], mb=[3, 3, 3, 3],
    ))
    div = out["divergence"]
    assert div["area_tv_distance"] == 0.0
    assert div["stock_tv_distance"] == 0.0
    assert div["divergence_high"] is False
    assert div["flag"] == "divergence_low"


def test_divergence_ignores_ineligible_cells():
    # celula com AGB NaN fica fora; mask extra exclui outra
    out = compute_divergence_from_arrays(
        eligible_mask=[True, False, False, True],
        **_base_kwargs(ibge=[1, 1, 2, 3], mb=[3, 3, 3, 3],
                        agb=[100.0, 100.0, np.nan, 100.0]),
    )
    assert out["n_eligible_cells"] == 2
    div = out["divergence"]
    assert div["divergence_high"] is True
