"""Blocos espaciais com buffer para reduzir vazamento por autocorrelação."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pyproj import Transformer


def assign_spatial_blocks(
    df: pd.DataFrame,
    *,
    block_size_m: float = 100_000.0,
    x_col: str = "lon",
    y_col: str = "lat",
    crs_in: str = "EPSG:4326",
    crs_metric: str = "EPSG:5880",
) -> pd.DataFrame:
    out = df.copy()
    transformer = Transformer.from_crs(crs_in, crs_metric, always_xy=True)
    x, y = transformer.transform(out[x_col].to_numpy(), out[y_col].to_numpy())
    out["_x_m"] = np.asarray(x, dtype="float64")
    out["_y_m"] = np.asarray(y, dtype="float64")
    bx = np.floor(out["_x_m"] / block_size_m).astype("int64")
    by = np.floor(out["_y_m"] / block_size_m).astype("int64")
    out["block_x"] = bx
    out["block_y"] = by
    out["block_id"] = bx.astype(str) + "_" + by.astype(str)
    return out


def spatial_cv_folds(
    df: pd.DataFrame,
    *,
    block_size_m: float = 100_000.0,
    buffer_m: float = 25_000.0,
    max_folds: int = 50,
    x_col: str = "lon",
    y_col: str = "lat",
    crs_in: str = "EPSG:4326",
    crs_metric: str = "EPSG:5880",
) -> tuple[list[dict[str, Any]], str]:
    """Folds espaciais buffered com cobertura OOF completa.

    Se o número de blocos <= ``max_folds``, faz leave-one-block-out (cada linha é testada uma
    vez). Caso contrário, agrupa blocos vizinhos em ``max_folds`` folds e mantém o buffer.
    Retorna ``(folds, cv_mode)``.
    """
    data = assign_spatial_blocks(
        df, block_size_m=block_size_m, x_col=x_col, y_col=y_col,
        crs_in=crs_in, crs_metric=crs_metric,
    )
    blocks = (data.groupby("block_id")
              .agg(cx=("_x_m", "mean"), cy=("_y_m", "mean"))
              .reset_index().sort_values(["cx", "cy"]).reset_index(drop=True))
    if blocks.empty:
        raise ValueError("nenhum bloco espacial")
    if len(blocks) <= max_folds:
        groups = [[b] for b in blocks["block_id"]]
        mode = "spatial_block_buffer"
    else:
        groups = [list(g) for g in np.array_split(blocks["block_id"].to_numpy(), max_folds)]
        mode = "spatial_group_buffer"

    folds: list[dict[str, Any]] = []
    for gi, group_blocks in enumerate(groups):
        group_blocks = [b for b in group_blocks if isinstance(b, str)]
        if not group_blocks:
            continue
        test_mask = data["block_id"].isin(group_blocks)
        test_idx = data.index[test_mask].to_numpy()
        if len(test_idx) == 0:
            continue
        g = data[test_mask]
        xmin, xmax = g["_x_m"].min() - buffer_m, g["_x_m"].max() + buffer_m
        ymin, ymax = g["_y_m"].min() - buffer_m, g["_y_m"].max() + buffer_m
        in_buffer = (
            (data["_x_m"] >= xmin) & (data["_x_m"] <= xmax)
            & (data["_y_m"] >= ymin) & (data["_y_m"] <= ymax)
        )
        train_idx = data.index[~in_buffer].to_numpy()
        buffer_used = buffer_m
        if len(train_idx) == 0:
            train_idx = data.index[~test_mask].to_numpy()
            buffer_used = 0.0
        if len(train_idx) == 0:
            continue
        folds.append({
            "fold": len(folds),
            "block_id": group_blocks[0] if len(group_blocks) == 1 else f"group_{gi}",
            "train_idx": train_idx,
            "test_idx": test_idx,
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "block_size_m": block_size_m,
            "buffer_m": buffer_used,
        })
    if not folds:
        raise ValueError("nenhum fold espacial valido")
    return folds, mode


def leave_one_source_out_folds(
    df: pd.DataFrame,
    *,
    source_col: str = "source",
    min_test: int = 1,
    min_train: int = 1,
) -> list[dict[str, Any]]:
    """Folds leave-one-source-out reutilizaveis (R-07/R-06).

    Cada fold deixa uma fonte inteira fora do treino; nenhuma linha da fonte
    held-out entra em ``train_idx``. Fontes com ``n < min_test`` ou que deixariam
    treino com ``n < min_train`` sao ignoradas. Indices sao rotulos de
    ``df.index`` (como em ``spatial_cv_folds``).
    """
    if source_col not in df.columns:
        raise KeyError(f"leave_one_source_out_folds: coluna {source_col!r} ausente")
    sources = df[source_col].astype(str)
    unique_sources = sorted(sources.unique())
    folds: list[dict[str, Any]] = []
    for held_out in unique_sources:
        test_mask = sources == held_out
        test_idx = df.index[test_mask].to_numpy()
        if len(test_idx) < min_test:
            continue
        train_idx = df.index[~test_mask].to_numpy()
        if len(train_idx) < min_train:
            continue
        folds.append({
            "fold": len(folds),
            "held_out_source": held_out,
            "train_idx": train_idx,
            "test_idx": test_idx,
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "train_sources": sorted(sources[~test_mask].unique().tolist()),
            "test_sources": [held_out],
            "leakage_check": bool(
                set(test_idx.tolist()).isdisjoint(set(train_idx.tolist()))
            ),
        })
    if not folds:
        raise ValueError("nenhum fold leave-one-source-out valido")
    return folds


def nearest_training_distance_km(
    lon, lat, train_lon, train_lat,
) -> tuple[np.ndarray, np.ndarray]:
    """Distância haversine (km) de cada ponto à amostra de treino mais próxima.

    Retorna ``(distancias_km, indices)``; ``indices`` aponta para o array de
    treino. Útil para sinalizar/excluir parcelas de validação próximas ao treino
    (ADR-0024, docs/125).
    """
    x = np.asarray(lon, dtype="float64")
    y = np.asarray(lat, dtype="float64")
    tx = np.asarray(train_lon, dtype="float64")
    ty = np.asarray(train_lat, dtype="float64")
    valid = np.isfinite(x) & np.isfinite(y)
    dist = np.full(len(x), np.nan, dtype="float64")
    idx = np.full(len(x), -1, dtype="int64")
    if not len(tx) or not valid.any():
        return dist, idx
    ok = np.isfinite(tx) & np.isfinite(ty)
    tx, ty = tx[ok], ty[ok]
    t_index = np.flatnonzero(ok)
    if not len(tx):
        return dist, idx
    r_km = 6371.0088
    lat1 = np.deg2rad(y[valid])[:, None]
    lon1 = np.deg2rad(x[valid])[:, None]
    lat2 = np.deg2rad(ty)[None, :]
    lon2 = np.deg2rad(tx)[None, :]
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    d = 2 * r_km * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    j = np.argmin(d, axis=1)
    dist[valid] = d[np.arange(len(j)), j]
    idx[valid] = t_index[j]
    return dist, idx


def spatial_block_folds(
    df: pd.DataFrame,
    *,
    block_size_m: float = 100_000.0,
    buffer_m: float = 25_000.0,
    x_col: str = "lon",
    y_col: str = "lat",
    crs_in: str = "EPSG:4326",
    crs_metric: str = "EPSG:5880",
    min_test: int = 3,
) -> list[dict[str, Any]]:
    """Folds leave-one-block-out; exclui do treino pontos dentro do buffer do bloco teste."""
    data = assign_spatial_blocks(
        df, block_size_m=block_size_m, x_col=x_col, y_col=y_col,
        crs_in=crs_in, crs_metric=crs_metric,
    )
    folds: list[dict[str, Any]] = []
    for block_id, group in data.groupby("block_id", sort=True):
        test_idx = group.index.to_numpy()
        if len(test_idx) < min_test:
            continue
        xmin, xmax = group["_x_m"].min() - buffer_m, group["_x_m"].max() + buffer_m
        ymin, ymax = group["_y_m"].min() - buffer_m, group["_y_m"].max() + buffer_m
        in_buffer = (
            (data["_x_m"] >= xmin) & (data["_x_m"] <= xmax)
            & (data["_y_m"] >= ymin) & (data["_y_m"] <= ymax)
        )
        train_idx = data.index[~in_buffer].to_numpy()
        if len(train_idx) == 0:
            continue
        folds.append({
            "fold": len(folds),
            "block_id": block_id,
            "train_idx": train_idx,
            "test_idx": test_idx,
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "block_size_m": block_size_m,
            "buffer_m": buffer_m,
        })
    if not folds:
        raise ValueError("nenhum bloco com amostra suficiente para validação espacial")
    return folds
