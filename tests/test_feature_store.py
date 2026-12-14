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
