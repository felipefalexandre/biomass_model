"""Features multi-ano de indices de vegetacao (S2 anual) para pontos.

Reaproveita o padrao do multi-ano de clima: para cada ano, amostra os indices no composto
anual e agrega em estatisticas temporais (media, tendencia, min/max, mudanca).

Uso no modelo local: o alvo e a AGB do inventario (ano Y); as features temporais descrevem
a trajetoria da vegetacao (ex.: 2018-2025) e ajudam a estimar o estado mais atual.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

INDICES = ("ndvi", "ndmi", "nirv", "nbr", "ndii", "ndvi_p10", "ndvi_p90",
           "ndvi_amp", "nobs", "valid_fraction")


def annual_index_table(composites: dict[int, str | Path], lon, lat) -> pd.DataFrame:
    """Amostra indices de cada composto anual; colunas ``{indice}_{ano}``."""
    import rasterio
    from rasterio.enums import Resampling

    from .features import sample_raster

    lon = np.asarray(lon, dtype="float64")
    lat = np.asarray(lat, dtype="float64")
    out = pd.DataFrame(index=pd.RangeIndex(len(lon)))
    for year, path in sorted(composites.items()):
        with rasterio.open(path) as ds:
            desc = [str(d).lower() for d in (ds.descriptions or ())]
        names = [n for n in INDICES if n in desc]
        if not names:
            continue
        idx = [desc.index(n) + 1 for n in names]
        values = sample_raster(path, lon, lat, indexes=idx, resampling=Resampling.nearest)
        for j, name in enumerate(names):
            out[f"{name}_{year}"] = values[:, j]
    return out


def temporal_summary(annual: pd.DataFrame, years: list[int],
                     indices: tuple[str, ...] = INDICES) -> pd.DataFrame:
    """Estatisticas temporais por indice (media, tendencia, min/max, mudanca)."""
    out = pd.DataFrame(index=annual.index)
    for name in indices:
        cols = [f"{name}_{y}" for y in years if f"{name}_{y}" in annual.columns]
        if not cols:
            continue
        mat = annual[cols].to_numpy(dtype="float64")
        x = np.asarray(years[:len(cols)], dtype="float64")
        with np.errstate(invalid="ignore"):
            out[f"veg_{name}_mean"] = np.nanmean(mat, axis=1)
            out[f"veg_{name}_std"] = np.nanstd(mat, axis=1)
            out[f"veg_{name}_min"] = np.nanmin(mat, axis=1)
            out[f"veg_{name}_max"] = np.nanmax(mat, axis=1)
            out[f"veg_{name}_first"] = mat[:, 0]
            out[f"veg_{name}_last"] = mat[:, -1]
            out[f"veg_{name}_change"] = mat[:, -1] - mat[:, 0]
        trend = np.full(len(mat), np.nan)
        for i, row in enumerate(mat):
            ok = np.isfinite(row)
            if ok.sum() >= 2:
                trend[i] = float(np.polyfit(x[ok], row[ok], 1)[0])
        out[f"veg_{name}_trend"] = trend
        out[f"veg_{name}_n_years"] = np.isfinite(mat).sum(axis=1)
    return out


def year_window(year: int, *, past: int = 5, future: int = 3) -> tuple[list[int], list[int]]:
    """Anos de passado (incluindo o ano) e de futuro (excluindo o ano)."""
    past_years = list(range(int(year) - int(past), int(year) + 1))
    future_years = list(range(int(year) + 1, int(year) + int(future) + 1))
    return past_years, future_years


def _window_summary(annual: pd.DataFrame, name: str, years: list[int]) -> pd.DataFrame:
    cols = [f"{name}_{y}" for y in years if f"{name}_{y}" in annual.columns]
    out = pd.DataFrame(index=annual.index)
    if not cols:
        return out
    mat = annual[cols].to_numpy(dtype="float64")
    valid_years = np.asarray(years[:len(cols)], dtype="float64")
    with np.errstate(invalid="ignore"):
        out["mean"] = np.nanmean(mat, axis=1)
        out["std"] = np.nanstd(mat, axis=1)
        out["min"] = np.nanmin(mat, axis=1)
        out["max"] = np.nanmax(mat, axis=1)
        out["first"] = mat[:, 0]
        out["last"] = mat[:, -1]
        out["change"] = mat[:, -1] - mat[:, 0]
        trend = np.full(len(mat), np.nan)
        for i, row in enumerate(mat):
            ok = np.isfinite(row)
            if ok.sum() >= 2:
                trend[i] = float(np.polyfit(valid_years[ok], row[ok], 1)[0])
        out["trend"] = trend
        out["n_years"] = np.isfinite(mat).sum(axis=1)
    return out


def trajectory_features(
    annual: pd.DataFrame,
    year: int,
    *,
    past: int = 5,
    future: int = 3,
    include_future: bool = True,
    indices: tuple[str, ...] = INDICES,
) -> pd.DataFrame:
    """Resumo da trajetória **antes e depois** do ano da observação.

    O passado (incluindo o ano) é utilizável como feature causal; o futuro serve
    para diagnóstico de transição e modelos retrospectivos. Para o mapa anual
    operacional use ``include_future=False``.
    """
    past_years, future_years = year_window(year, past=past, future=future)
    out = pd.DataFrame(index=annual.index)
    for name in indices:
        past_summary = _window_summary(annual, name, past_years)
        for column, values in past_summary.items():
            out[f"veg_{name}_past_{column}"] = values
        if include_future:
            future_summary = _window_summary(annual, name, future_years)
            for column, values in future_summary.items():
                out[f"veg_{name}_future_{column}"] = values
            if ("mean" in past_summary.columns
                    and "mean" in future_summary.columns):
                out[f"veg_{name}_future_minus_past"] = (
                    future_summary["mean"] - past_summary["mean"])
    return out


def year_from_path(path: str | Path) -> int:
    import re
    match = re.search(r"(19|20)\d{2}", Path(path).name)
    if not match:
        raise ValueError(f"ano nao encontrado no nome: {path}")
    return int(match.group(0))
