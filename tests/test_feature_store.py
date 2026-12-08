import pandas as pd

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


def test_export_drops_feature_na(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    store.upsert_layer("static", pd.DataFrame({"observation_id": ["a"], "s2_ndvi": [0.5],
                                                "feature_na": [False]}), version="1")
    out = store.export()
    assert not any(c.startswith("feature_na") for c in out.columns)
    assert out.set_index("observation_id").loc["a", "s2_ndvi"] == 0.5
