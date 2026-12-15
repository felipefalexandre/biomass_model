import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from biomass_model.feature_catalog import (
    feature_columns_hash,
    validate_feature_columns,
)
from biomass_model.model_registry import load_registry, register_model
from biomass_model.training.field import train_field_model


def test_feature_catalog_blocks_forbidden_prefixes_and_tokens():
    ok = validate_feature_columns(
        ["s2_ndvi", "elev", "cat_biome_Amazonia", "mb_forest_frac"],
    )
    assert ok["n_columns"] == 4
    assert ok["feature_columns_hash"] == feature_columns_hash(
        ["s2_ndvi", "elev", "cat_biome_Amazonia", "mb_forest_frac"]
    )
    assert "forbidden_prefixes" in ok

    for bad in ("als_chm", "gedi_agbd", "lidar_height", "icesat2_h",
                "lon", "lat", "lon_lowestmode"):
        with pytest.raises(ValueError, match="vedadas|fora do catalogo"):
            validate_feature_columns(["s2_ndvi", bad])
    with pytest.raises(ValueError, match="fora do catalogo"):
        validate_feature_columns(["s2_ndvi", "random_feature"])


def _feature_table(n=30, extra=None):
    rng = np.random.default_rng(42)
    rows = []
    for i in range(n):
        block = i // 10
        lon = -50.0 + block * 2.0 + rng.normal(0, 0.02)
        lat = -15.0 + rng.normal(0, 0.02)
        ndvi = 0.5 + 0.1 * block + rng.normal(0, 0.01)
        elev = 500 + 50 * block + rng.normal(0, 5)
        row = {
            "observation_id": f"t:{i}", "source": "test", "lon": lon, "lat": lat,
            "ls_ndvi": ndvi, "elev": elev,
            "mapbiomas_class": 3, "fitofisionomia_group": "savanna",
            "biome": "Cerrado", "feature_na": False,
            "agb_mg_ha": 10 + 100 * ndvi + 0.02 * elev + rng.normal(0, 1),
        }
        if extra:
            row.update(extra)
        rows.append(row)
    return pd.DataFrame(rows)


def test_train_field_blocks_forbidden_feature_als(tmp_path):
    csv = tmp_path / "features_als.csv"
    _feature_table(extra={"als_chm": 10.0}).to_csv(csv, index=False)
    with pytest.raises(ValueError, match="als_chm"):
        train_field_model(
            csv, tmp_path / "model", block_size_m=100_000, buffer_m=20_000,
            n_estimators=10, min_test=3, use_categoricals=False,
        )


def test_train_field_reproducibility_hash_and_registry_fields(tmp_path):
    csv = tmp_path / "features.csv"
    _feature_table().to_csv(csv, index=False)
    kwargs = dict(
        block_size_m=100_000, buffer_m=20_000, n_estimators=20,
        min_samples_leaf=1, min_test=3, use_categoricals=False, seed=7,
        command="pytest train-field fixture --seed 7",
    )
    first = train_field_model(csv, tmp_path / "m1", **kwargs)
    second = train_field_model(csv, tmp_path / "m2", **kwargs)
    assert first["reproducibility"] == second["reproducibility"]
    rec = first["reproducibility"]
    assert rec["data_sha256"] == hashlib.sha256(csv.read_bytes()).hexdigest()
    assert rec["features_sha256"] == feature_columns_hash(first["features"])
    assert rec["seed"] == 7
    assert rec["command"].startswith("pytest train-field")
    assert rec["environment"]["packages"]["numpy"]
    assert rec["environment"]["packages"]["scikit-learn"]
    assert "commit" in rec
    assert rec["record_hash"] == second["reproducibility"]["record_hash"]
    assert first["feature_validation"]["feature_columns_hash"] == rec["features_sha256"]

    metrics = tmp_path / "m1.metrics.json"
    payload = json.loads(metrics.read_text(encoding="utf-8"))
    assert payload["data_sha256"] == rec["data_sha256"]
    assert payload["reproducibility"]["record_hash"] == rec["record_hash"]

    registry = tmp_path / "registry"
    register_model(metrics, registry)
    record = load_registry(registry)["models"][0]
    assert record["data_sha256"] == rec["data_sha256"]
    assert record["features_sha256"] == rec["features_sha256"]
    assert record["seed"] == 7
    assert record["command"] == rec["command"]
    assert record["environment"]["packages"]["pandas"]
    assert record["reproducibility"]["record_hash"] == rec["record_hash"]
