import numpy as np
import pytest

from biomass_model.vegetation_mask import (
    EXCLUDED_CLASSES,
    VEGETATION_CLASSES,
    canonical_domain_classes,
    class_group,
    class_name,
    domain_kind,
    is_vegetation,
    validate_domain_classes,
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


def test_canonical_domain_has_24_vegetation_classes():
    domain = canonical_domain_classes()
    assert len(domain) == 24
    assert domain == tuple(sorted(VEGETATION_CLASSES))
    assert set(domain) == {
        3, 4, 5, 6, 7, 9, 11, 12, 15, 20, 21, 32,
        35, 39, 40, 41, 46, 47, 48, 49, 50, 62, 77, 84,
    }
    assert all(is_vegetation(code) for code in domain)
    assert vegetation_mask(list(domain)).all()


def test_validate_domain_classes_accepts_all_24_and_normalizes():
    domain = canonical_domain_classes()
    assert validate_domain_classes(domain) == domain
    # subset/override explícito, duplicatas e ordem arbitrária
    assert validate_domain_classes([15, 3, 3, 4]) == (3, 4, 15)
    # códigos numéricos integrais da grade são aceitos
    assert validate_domain_classes([3.0, np.int64(4)]) == (3, 4)


def test_validate_domain_classes_rejects_excluded_classes():
    assert len(EXCLUDED_CLASSES) == 10
    for code in sorted(EXCLUDED_CLASSES):
        assert not is_vegetation(code)
        with pytest.raises(ValueError, match="excluída"):
            validate_domain_classes([code])
    # domínio misto com classe excluída também falha
    with pytest.raises(ValueError, match="excluída"):
        validate_domain_classes([3, 4, 33])


def test_validate_domain_classes_rejects_unknown_nan_and_invalid():
    for code in (0, 2, 26, 999, -1):
        assert not is_vegetation(code)
        with pytest.raises(ValueError, match="desconhecido"):
            validate_domain_classes([code])
    for bad in (np.nan, np.inf, -np.inf, 3.5, None, "3", True, np.bool_(False)):
        with pytest.raises(ValueError):
            validate_domain_classes([bad])
    assert not is_vegetation(np.nan)
    assert not is_vegetation(None)
    assert not is_vegetation(np.inf)
    assert vegetation_mask(
        np.array([3.0, np.nan, np.inf, 4.0])
    ).tolist() == [True, False, False, True]


def test_validate_domain_classes_fail_closed_for_missing_or_empty():
    with pytest.raises(ValueError, match="ausente"):
        validate_domain_classes(None)
    with pytest.raises(ValueError, match="vazio"):
        validate_domain_classes([])
    with pytest.raises(ValueError, match="vazio"):
        validate_domain_classes(())
    with pytest.raises(ValueError):
        validate_domain_classes("3,4")
    # override explícito para diagnóstico/compatibilidade controlada
    assert validate_domain_classes(None, allow_empty=True) == ()
    assert validate_domain_classes([], allow_empty=True) == ()


def test_domain_kind_distinguishes_canonical_reduced_and_empty_override():
    assert domain_kind(canonical_domain_classes()) == "canonical"
    assert domain_kind(None) == "empty_override"
    assert domain_kind(()) == "empty_override"
    # override explícito (3,4) é domínio reduzido, não equivalente ao canônico
    assert domain_kind((3, 4)) == "reduced"
    assert domain_kind([15, 3]) == "reduced"
    with pytest.raises(ValueError):
        domain_kind((33,))
