import copy

import pytest

from biomass_model.model_card import (
    MODEL_CARD_SCHEMA_VERSION,
    validate_model_card,
)


def _card():
    return {
        "schema_version": MODEL_CARD_SCHEMA_VERSION,
        "card_id": "produto_c_test_2018_v1",
        "artifact_type": "product_c",
        "artifact_version": "produto_c_test_2018_v1",
        "created_date": "2026-12-17",
        "base_commit": "9cb8d11",
        "status": {
            "experimental": True,
            "champion": False,
            "mrv_ready": False,
            "mrv_status": "not_MRV",
        },
        "domain": {
            "source": "VEGETATION_CLASSES",
            "domain_kind": "canonical",
            "domain_classes": [3, 4, 6],
            "supported_classes": [3, 6],
            "support_policy": {
                "version": "support_min_n_v1",
                "min_support_n": 3,
            },
        },
        "target": {
            "version": "agb_target_v1",
            "definition": "total_v1",
            "woody_fallback_excluded": True,
            "unit": "Mg/ha",
        },
        "grid": {
            "resolution_m": 30,
            "crs": "EPSG:32722",
            "year": 2018,
            "source": "par2018_agb_5km_30m_degrad.tif",
        },
        "hashes": {
            "map": "a" * 64,
            "contract": "b" * 64,
        },
        "limitations": [
            {"ticket": "D-T25", "description": "G2 draft; sem validacao final"},
        ],
        "changelog": [
            {"date": "2026-12-17", "commit": "9cb8d11", "change": "card inicial"},
        ],
    }


def test_validate_model_card_accepts_complete_experimental_card():
    result = validate_model_card(_card())
    assert result["valid"] is True
    assert result["card_id"] == "produto_c_test_2018_v1"
    assert result["n_limitations"] == 1
    assert result["n_hashes"] == 2


def _without(key):
    card = _card()
    card.pop(key)
    return card


@pytest.mark.parametrize("mutation", [
    "missing_domain", "empty_domain", "no_support", "empty_domain_classes",
    "empty_hashes", "bad_hash", "empty_limitations", "bad_limitation",
    "empty_changelog", "bad_changelog", "not_experimental", "champion",
    "mrv_ready", "missing_grid", "missing_target",
])
def test_validate_model_card_rejects_incomplete_or_indecent_card(mutation):
    card = _card()
    if mutation == "missing_domain":
        card = _without("domain")
    elif mutation == "empty_domain":
        card["domain"] = {}
    elif mutation == "no_support":
        card["domain"].pop("support_policy")
        card["domain"].pop("supported_classes")
    elif mutation == "empty_domain_classes":
        card["domain"]["domain_classes"] = []
    elif mutation == "empty_hashes":
        card["hashes"] = {}
    elif mutation == "bad_hash":
        card["hashes"]["map"] = "xyz"
    elif mutation == "empty_limitations":
        card["limitations"] = []
    elif mutation == "bad_limitation":
        card["limitations"] = [{"ticket": "", "description": ""}]
    elif mutation == "empty_changelog":
        card["changelog"] = []
    elif mutation == "bad_changelog":
        card["changelog"] = [{"date": "", "commit": "", "change": ""}]
    elif mutation == "not_experimental":
        card["status"]["experimental"] = False
    elif mutation == "champion":
        card["status"]["champion"] = True
    elif mutation == "mrv_ready":
        card["status"]["mrv_ready"] = True
        card["status"]["mrv_status"] = "MRV"
    elif mutation == "missing_grid":
        card = _without("grid")
    elif mutation == "missing_target":
        card = _without("target")
    with pytest.raises(ValueError):
        validate_model_card(copy.deepcopy(card))
