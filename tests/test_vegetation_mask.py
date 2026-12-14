import numpy as np

from biomass_model.vegetation_mask import (
    class_group,
    class_name,
    is_vegetation,
    vegetation_mask,
)


def test_vegetation_mask_includes_natural_pasture_agriculture():
    values = [3, 4, 6, 11, 12, 15, 21, 39, 41, 33, 24, 25, 30]
    mask = vegetation_mask(values)
    assert mask.tolist() == [True] * 9 + [False] * 4


def test_vegetation_mask_collection_11_crosswalk():
    # classes novas/atualizadas da Coleção 11 (legenda oficial)
    for code in (7, 20, 31, 35, 62, 77, 84, 23, 75, 91):
        assert is_vegetation(code) == (code in {7, 20, 35, 62, 77, 84})
    assert class_name(20) == "Cana"
    assert class_group(20) == "agriculture"
    assert class_group(62) == "agriculture"
    assert class_group(77) == "grassland"
    assert class_group(84) == "wetland"
    assert class_group(7) == "savanna"
    assert class_name(77) == "Formação Herbáceo Arbustiva"


def test_class_groups_and_names():
    assert class_group(3) == "forest"
    assert class_group(4) == "savanna"
    assert class_group(15) == "pasture"
    assert class_group(39) == "agriculture"
    assert class_group(21) == "mosaic"
    assert class_group(33) == "unknown"
    assert class_group(None) == "unknown"
    assert class_name(3) == "Formação Florestal"
    assert is_vegetation(15) and is_vegetation(3)
    assert not is_vegetation(33) and not is_vegetation(25)


def test_vegetation_mask_handles_nan_and_array():
    mask = vegetation_mask(np.array([3.0, np.nan, 15.0]))
    assert mask.tolist() == [True, False, True]
