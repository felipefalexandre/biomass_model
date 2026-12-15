import numpy as np
import pandas as pd

from biomass_model.validation.spatial import (assign_spatial_blocks,
                                              leave_one_source_out_folds,
                                              nearest_training_distance_km,
                                              spatial_block_folds,
                                              spatial_cv_folds)


def _points():
    rows = []
    for i, (lon, lat) in enumerate([
        (-50.0, -15.0), (-49.9, -15.0), (-49.8, -15.0),
        (-47.0, -15.0), (-46.9, -15.0), (-46.8, -15.0),
        (-44.0, -15.0), (-43.9, -15.0), (-43.8, -15.0),
    ]):
        rows.append({"id": i, "lon": lon, "lat": lat})
    return pd.DataFrame(rows)


def test_assign_spatial_blocks_adds_ids():
    out = assign_spatial_blocks(_points(), block_size_m=100_000)
    assert {"block_x", "block_y", "block_id", "_x_m", "_y_m"} <= set(out.columns)
    assert out["block_id"].nunique() >= 2


def test_spatial_block_folds_remove_buffer():
    folds = spatial_block_folds(_points(), block_size_m=100_000, buffer_m=25_000, min_test=3)
    assert len(folds) >= 2
    for fold in folds:
        assert fold["n_train"] > 0
        assert fold["n_test"] >= 3
        assert not set(fold["train_idx"]) & set(fold["test_idx"])


def test_spatial_cv_folds_full_coverage():
    folds, mode = spatial_cv_folds(_points(), block_size_m=100_000, buffer_m=25_000,
                                   max_folds=50)
    tested = np.concatenate([np.asarray(f["test_idx"]) for f in folds])
    assert len(tested) == 9
    assert len(set(tested.tolist())) == 9
    assert mode == "spatial_block_buffer"
    for fold in folds:
        assert not set(fold["train_idx"]) & set(fold["test_idx"])


def test_nearest_training_distance_km():
    dist, idx = nearest_training_distance_km(
        [-50.0, -49.0], [-15.0, -15.0],
        [-50.0, -45.0], [-15.0, -15.0],
    )
    assert dist[0] == 0.0
    assert idx[0] == 0
    assert 106 < dist[1] < 109
    assert idx[1] == 0


def test_spatial_cv_folds_groups_when_too_many_blocks():
    df = _points()
    folds, mode = spatial_cv_folds(df, block_size_m=100_000, buffer_m=25_000, max_folds=2)
    tested = np.concatenate([np.asarray(f["test_idx"]) for f in folds])
    assert mode == "spatial_group_buffer"
    assert len(set(tested.tolist())) == len(df)


def test_leave_one_source_out_folds_hold_out_whole_source():
    df = pd.DataFrame({
        "source": ["A", "A", "B", "B", "B", "C"],
        "value": [1, 2, 3, 4, 5, 6],
    })
    folds = leave_one_source_out_folds(df, source_col="source")
    assert [fold["held_out_source"] for fold in folds] == ["A", "B", "C"]
    by_source = {fold["held_out_source"]: fold for fold in folds}
    for source, fold in by_source.items():
        test_sources = set(df.loc[fold["test_idx"], "source"])
        train_sources = set(df.loc[fold["train_idx"], "source"])
        assert test_sources == {source}
        assert source not in train_sources
        assert fold["leakage_check"] is True
        assert fold["n_train"] + fold["n_test"] == len(df)
    assert by_source["A"]["n_test"] == 2
    assert by_source["C"]["n_test"] == 1

    # fontes com teste pequeno demais sao ignoradas
    small = leave_one_source_out_folds(df, source_col="source", min_test=2)
    assert [fold["held_out_source"] for fold in small] == ["A", "B"]
