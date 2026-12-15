import json

import pandas as pd
import pytest

from biomass_model.feature_store import FeatureStore


def _obs():
    return pd.DataFrame({
        "observation_id": ["a", "b"], "lon": [-47.5, -47.6], "lat": [-3.3, -3.4],
        "agb_mg_ha": [10.0, 20.0], "site": ["s1", "s2"],
    })


def test_feature_store_upsert_missing_export(tmp_path):
    store = FeatureStore(tmp_path / "area")
    assert store.register_observations(_obs()) == 2

    store.upsert_layer("static", pd.DataFrame({"observation_id": ["a"], "s2_ndvi": [0.5]}),
                       version="1")
    assert store.missing("static") == ["b"]

    store.upsert_layer("static", pd.DataFrame({"observation_id": ["b"], "s2_ndvi": [0.6]}),
                       version="1")
    assert store.missing("static") == []

    out = store.export()
    assert len(out) == 2
    idx = out.set_index("observation_id")
    assert idx.loc["b", "s2_ndvi"] == 0.6
    # alvo preservado da camada de observacoes
    assert idx.loc["a", "agb_mg_ha"] == 10.0


def test_export_derives_spectral_indices(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    static = pd.DataFrame({
        "observation_id": ["a", "b"],
        "s2_blue": [0.05, 0.04], "s2_green": [0.2, 0.18], "s2_red": [0.1, 0.09],
        "s2_nir": [0.5, 0.45], "s2_swir16": [0.2, 0.19], "s2_swir22": [0.15, 0.14],
    })
    store.upsert_layer("static", static, version="1")
    out = store.export()
    assert "s2_savi" in out.columns and "s2_gndvi" in out.columns
    row = out.loc[out["observation_id"] == "a", "s2_ndvi"].iloc[0]
    assert row == pytest.approx((0.5 - 0.1) / (0.5 + 0.1))


def test_feature_store_manifest(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    store.upsert_layer("veg", pd.DataFrame({"observation_id": ["a"], "veg_ndvi_mean": [0.7]}),
                       version="2018-2025", params={"n_years": 8})
    status = store.status()
    assert status["n_observations"] == 2
    assert status["layers"]["veg"]["rows"] == 1
    assert status["layers"]["veg"]["missing"] == 1
    assert status["manifest"]["layers"]["veg"]["params"]["n_years"] == 8


def test_stale_versions(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    store.upsert_layer("veg", pd.DataFrame({"observation_id": ["a"], "veg_ndvi_mean": [0.7]}),
                       version="2018-2025")
    assert store.stale_versions({"veg": "2018-2025"}) == {}
    stale = store.stale_versions({"veg": "2019-2025", "climate": "1"})
    assert "veg" in stale
    assert stale["climate"] == "ausente"


def test_register_observations_drops_features(tmp_path):
    store = FeatureStore(tmp_path / "area")
    frame = _obs()
    frame["s2_ndvi"] = [0.5, 0.6]
    store.register_observations(frame)
    assert "s2_ndvi" not in store.observations().columns
    assert "agb_mg_ha" in store.observations().columns


def test_export_derives_feature_year_offset(tmp_path):
    store = FeatureStore(tmp_path / "area")
    frame = _obs()
    frame["year"] = [2015, 2018]
    store.register_observations(frame)
    static = pd.DataFrame({
        "observation_id": ["a", "b"],
        "s2_ndvi": [0.5, 0.6],
        "feature_year": [2017.0, 2018.0],
    })
    store.upsert_layer("static", static, version="1")
    out = store.export().set_index("observation_id")
    assert out.loc["a", "feature_year_offset"] == 2.0
    assert out.loc["b", "feature_year_offset"] == 0.0


def test_export_drops_feature_na(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    store.upsert_layer("static", pd.DataFrame({"observation_id": ["a"], "s2_ndvi": [0.5],
                                                "feature_na": [False]}), version="1")
    out = store.export()
    assert not any(c.startswith("feature_na") for c in out.columns)
    assert out.set_index("observation_id").loc["a", "s2_ndvi"] == 0.5


def test_export_adds_plausibility_flags_with_reason(tmp_path):
    store = FeatureStore(tmp_path / "area")
    frame = pd.DataFrame({
        "observation_id": ["ok", "low", "high"],
        "lon": [-50.0, -50.1, -50.2],
        "lat": [-10.0, -10.1, -10.2],
        "agb_mg_ha": [50.0, 0.05, 1944.75],
    })
    store.register_observations(frame)
    out = store.export().set_index("observation_id")
    assert out.loc["ok", "plausibility_flag"] == False  # noqa: E712
    assert out.loc["low", "plausibility_flag"] == True  # noqa: E712
    assert "abaixo_minimo_suspeito" in out.loc["low", "plausibility_reason"]
    assert "acima_limite_plausivel" in out.loc["high", "plausibility_reason"]


def test_target_roundtrip_preserves_definition_total_and_plausibility(tmp_path):
    from biomass_model.target_observations import target_to_observations

    target = pd.DataFrame({
        "ua": ["UA_1", "UA_2"],
        "tier": ["B", "B"],
        "suporte": ["celula_1km", "celula_1km"],
        "source": ["IFN/SFB", "IFN/SFB"],
        "source_version": ["teste", "teste"],
        "ano": [2018, 2018],
        "bioma": ["Amazônia", "Cerrado"],
        "fitofisionomia": ["Floresta Ombrófila Densa", "Savana"],
        "classe_mapbiomas": [3, 4],
        "agb_min_mg_ha": [10.0, 10.0],
        "agb_mg_ha": [20.0, 1944.75],
        "agb_mediana_mg_ha": [20.0, 1944.75],
        "agb_max_mg_ha": [30.0, 2000.0],
        "n_equacoes": [5, 5],
        "spread_razao": [2.0, 2.0],
        "precisao_decimais": [2, 2],
        "area_pegada_ha": [0.4, 0.4],
        "n_repeticoes": [1, 1],
        "lon": [-60.0, -47.0],
        "lat": [-10.0, -15.0],
    })
    observations = target_to_observations(target)
    store = FeatureStore(tmp_path / "store")
    store.register_observations(observations)
    store.upsert_layer(
        "static", pd.DataFrame({"observation_id": ["target:UA_1", "target:UA_2"],
                                "s2_ndvi": [0.5, 0.6]}), version="1",
    )
    exported = store.export()
    assert exported.attrs["target_version"] == "agb_target_v1"
    manifest = json.loads(store.manifest_path.read_text(encoding="utf-8"))
    assert manifest["target"]["version"] == "agb_target_v1"
    assert manifest["target"]["woody_fallback_policy"] == "exclude"
    idx = exported.set_index("observation_id")
    assert set(idx["agb_target_definition"]) == {"total_v1"}
    assert idx.loc["target:UA_1", "agb_total_mg_ha"] == 22.0
    assert idx.loc["target:UA_1", "agb_total_method"] == "woody_ifn_plus_nonwoody_default_v1"
    assert str(idx.loc["target:UA_1", "plausibility_flag"]).lower() == "false"
    assert "acima_limite_plausivel" in idx.loc["target:UA_2", "plausibility_reason"]
    # mapbiomas_class e preservado em observations/export (R-04/D-T13)
    assert "mapbiomas_class" in store.observations().columns
    assert int(idx.loc["target:UA_1", "mapbiomas_class"]) == 3
    assert int(idx.loc["target:UA_2", "mapbiomas_class"]) == 4
    assert "mapbiomas_class" in exported.columns
