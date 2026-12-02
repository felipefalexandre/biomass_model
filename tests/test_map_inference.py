import pandas as pd

from biomass_model.inference.map import _encode_categoricals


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
