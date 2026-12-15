import pandas as pd

from biomass_model.inventory.schema import (
    normalize_observations,
    validate_observations,
)


def _row(**overrides):
    row = {
        "observation_id": "x:1",
        "site": "1",
        "source": "test",
        "source_version": "1",
        "observation_type": "field",
        "reference_date": "2020-01-01",
        "geometry_wkt": "POINT (-50 -10)",
        "crs": "EPSG:4326",
        "lon": -50,
        "lat": -10,
        "location_accuracy_m": 10,
        "support_area_ha": 1,
        "biome": "Cerrado",
        "fitofisionomia": "Savana",
        "fitofisionomia_group": "savanna",
        "mapbiomas_class": 4,
        "agb_mg_ha": 20,
        "agb_uncertainty_mg_ha": 2,
        "uncertainty_type": "se",
        "method": "field",
        "allometric_equation": "",
        "quality_flags": "",
        "license": "CC BY",
        "citation": "test",
        "model_status": "validation",
        "notes": "",
    }
    row.update(overrides)
    return row


def test_schema_has_evidence_and_support_columns():
    out = normalize_observations(pd.DataFrame([_row()]))
    for column in ("evidence_tier", "fit_for_use", "support_type", "spatial_use",
                   "biomass_definition", "independent", "uncertainty_components",
                   "agb_target_definition", "agb_fallback_reason"):
        assert column in out.columns
        assert out.loc[0, column] == ""


def test_validate_accepts_known_evidence_and_flags_unknown():
    ok = normalize_observations(pd.DataFrame([
        _row(evidence_tier="T2", fit_for_use="validation",
             support_type="plot", spatial_use="buffer"),
    ]))
    assert validate_observations(ok)["warnings"] == []

    bad = pd.DataFrame([
        _row(evidence_tier="T9", fit_for_use="target;foo",
             support_type="pixel", spatial_use="exact"),
    ])
    warnings = validate_observations(bad)["warnings"]
    assert any("evidence_tier" in w for w in warnings)
    assert any("fit_for_use" in w for w in warnings)
    assert any("support_type" in w for w in warnings)
    assert any("spatial_use" in w for w in warnings)
