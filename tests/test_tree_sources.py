import pytest

from biomass_model.inventory.tree_sources import (
    TREE_SOURCE_SCHEMA_VERSION,
    can_ingest_tree_source,
    tree_source_requirements,
    validate_tree_source_metadata,
)


def _metadata(**overrides):
    data = {
        "tree_file_sha256": "a" * 64,
        "equation": {
            "name": "Chave2005",
            "version": "2005_local",
            "executable": True,
            "source": "Chave et al. 2005",
        },
        "wood_density": {"source": "GWDD", "rank": "species"},
        "height_imputation": {"method": "measured_height"},
        "plot_aggregation_rule": "sum_tree_agb / plot_area_m2",
    }
    data.update(overrides)
    return data


def test_tree_source_schema_complete_grants_reproducible_true():
    out = validate_tree_source_metadata(_metadata())
    assert out["tree_reproducible"] is True
    assert out["schema_version"] == TREE_SOURCE_SCHEMA_VERSION
    assert can_ingest_tree_source(_metadata()) is True
    req = tree_source_requirements()
    assert "tree_file_sha256" in req["required"]
    assert "IFN" in req["ifn_note"]


def test_tree_source_schema_blocks_missing_required_fields():
    cases = [
        {"tree_file_sha256": "xyz"},
        {"equation": {"name": "x", "version": "1", "executable": False,
                      "source": "s"}},
        {"equation": {"name": "x", "version": "1", "executable": True,
                      "source": ""}},
        {"wood_density": {"source": "GWDD", "rank": "unknown"}},
        {"wood_density": {"source": "", "rank": "species"}},
        {"height_imputation": {"method": ""}},
        {"plot_aggregation_rule": ""},
    ]
    for override in cases:
        with pytest.raises(ValueError, match="bloqueada"):
            validate_tree_source_metadata(_metadata(**override))
        assert can_ingest_tree_source(_metadata(**override)) is False

    with pytest.raises(ValueError, match="bloqueada"):
        validate_tree_source_metadata({"tree_file_sha256": "a" * 64})
