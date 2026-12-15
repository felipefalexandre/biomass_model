import numpy as np
import pandas as pd
import pytest

from biomass_model.contract import (
    build_contract,
    check_features,
    contract_domain,
    contract_domain_classes,
    contract_result_status,
    contract_supported_classes,
)
from biomass_model.vegetation_mask import (
    EXCLUDED_CLASSES,
    VEGETATION_CLASSES,
    canonical_domain_classes,
)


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


def test_build_contract_defaults_to_canonical_domain():
    contract = build_contract(["s2_ndvi", "elev"])
    assert contract["domain_classes"] == list(canonical_domain_classes())
    assert len(contract["domain_classes"]) == 24
    assert set(contract["domain_classes"]) == set(VEGETATION_CLASSES)
    assert not set(contract["domain_classes"]) & set(EXCLUDED_CLASSES)


def test_build_contract_preserves_explicit_override_and_rejects_empty():
    override = build_contract(["s2_ndvi"], domain_classes=(3, 4))
    assert override["domain_classes"] == [3, 4]
    with pytest.raises(ValueError, match="vazio"):
        build_contract(["s2_ndvi"], domain_classes=())
    with pytest.raises(ValueError, match="vazio"):
        build_contract(["s2_ndvi"], domain_classes=[])
    with pytest.raises(ValueError, match="excluída"):
        build_contract(["s2_ndvi"], domain_classes=(3, 33))
    with pytest.raises(ValueError, match="desconhecido"):
        build_contract(["s2_ndvi"], domain_classes=(3, 999))


def test_build_contract_none_resolves_canonical_unless_diagnostic_override():
    contract = build_contract(["s2_ndvi"], domain_classes=None)
    assert contract["domain_classes"] == list(canonical_domain_classes())
    legacy = build_contract(
        ["s2_ndvi"], domain_classes=None, allow_empty_domain=True,
    )
    assert legacy["domain_classes"] is None
    # override explícito de diagnóstico também grava None
    assert build_contract(
        ["s2_ndvi"], domain_classes=(), allow_empty_domain=True,
    )["domain_classes"] is None


def test_contract_domain_classes_fail_closed_for_legacy_contracts():
    valid = build_contract(["s2_ndvi"])
    assert contract_domain_classes(valid) == canonical_domain_classes()
    override = {"domain_classes": [3, 4]}
    assert contract_domain_classes(override) == (3, 4)
    for legacy in ({}, None, {"domain_classes": None}, {"domain_classes": []}, {"domain_classes": ()}):
        with pytest.raises(ValueError, match="fail-closed"):
            contract_domain_classes(legacy)
        # somente diagnóstico/compatibilidade controlada aceita contrato legado
        assert contract_domain_classes(legacy, for_product=False) == ()
    with pytest.raises(ValueError):
        contract_domain_classes({"domain_classes": [33]})
    with pytest.raises(ValueError):
        contract_domain_classes({"domain_classes": [999]})


def test_build_contract_records_domain_kind_and_supported_classes():
    canonical = build_contract(["s2_ndvi"], supported_classes=(3, 4))
    assert canonical["domain_kind"] == "canonical"
    assert canonical["supported_classes"] == [3, 4]
    assert contract_supported_classes(canonical, canonical_domain_classes()) == (3, 4)
    reduced = build_contract(["s2_ndvi"], domain_classes=(3, 4))
    assert reduced["domain_kind"] == "reduced"
    assert reduced["supported_classes"] is None
    assert contract_supported_classes(reduced, (3, 4)) is None
    with pytest.raises(ValueError, match="fora do domínio"):
        build_contract(
            ["s2_ndvi"], domain_classes=(3, 4), supported_classes=(3, 15),
        )
    with pytest.raises(ValueError, match="fora do domínio"):
        contract_supported_classes(
            {"supported_classes": [3, 15]}, (3, 4),
        )
    empty = build_contract(
        ["s2_ndvi"], domain_classes=(), allow_empty_domain=True,
    )
    assert empty["domain_kind"] == "empty_override"
    assert empty["domain_classes"] is None
    info = contract_domain(empty, allow_legacy=True)
    assert info["domain_kind"] == "empty_override"
    assert info["legacy_contract"] is False
    assert info["domain_classes"] == ()
    with pytest.raises(ValueError, match="fail-closed"):
        contract_domain(empty)


def test_contract_domain_distinguishes_canonical_reduced_and_legacy():
    canonical = build_contract(["s2_ndvi"])
    info = contract_domain(canonical)
    assert info == {
        "domain_classes": canonical_domain_classes(),
        "domain_kind": "canonical",
        "legacy_contract": False,
    }
    reduced = build_contract(["s2_ndvi"], domain_classes=(3, 4))
    info = contract_domain(reduced)
    assert info["domain_classes"] == (3, 4)
    assert info["domain_kind"] == "reduced"
    assert info["legacy_contract"] is False
    legacy = {"domain_classes": None}
    with pytest.raises(ValueError, match="fail-closed"):
        contract_domain(legacy)
    info = contract_domain(legacy, allow_legacy=True)
    assert info == {
        "domain_classes": (),
        "domain_kind": "legacy_missing",
        "legacy_contract": True,
    }
    # domínio presente porém inválido nunca é aceito como legado
    with pytest.raises(ValueError):
        contract_domain({"domain_classes": [33]}, allow_legacy=True)


def test_contract_result_status_marks_legacy_and_empty_as_diagnostic():
    nominal = build_contract(["s2_ndvi"])
    assert contract_result_status(contract_domain(nominal)) == {
        "diagnostic_only": False,
        "product_status": "nominal_contract",
    }
    reduced = build_contract(["s2_ndvi"], domain_classes=(3, 4))
    assert contract_result_status(contract_domain(reduced)) == {
        "diagnostic_only": False,
        "product_status": "nominal_contract",
    }
    legacy = contract_domain({"domain_classes": None}, allow_legacy=True)
    assert contract_result_status(legacy) == {
        "diagnostic_only": True,
        "product_status": "diagnostic_legacy_contract",
    }
    empty = contract_domain(
        build_contract(
            ["s2_ndvi"], domain_classes=None, allow_empty_domain=True,
        ),
        allow_legacy=True,
    )
    assert contract_result_status(empty) == {
        "diagnostic_only": True,
        "product_status": "diagnostic_empty_domain",
    }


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
