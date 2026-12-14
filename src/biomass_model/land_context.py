"""Contexto MapBiomas: trajetória causal de classes e composição em buffer.

Separado de `features.py` para ser reutilizado tanto na extração de features de
treino (`feature_prep`) quanto na inferência do mapa (`inference.map`), garantindo
paridade das colunas `mb_*` (ADR-0038, docs/123).

- `history_trajectory_features`: resumos causais do histórico MapBiomas
  (2007..ano-1). Não usa o ano da observação nem anos futuros.
- `mapbiomas_history_trajectory`: lê os rasters e chama o resumo.
- `mapbiomas_buffer_composition`: composição de classes num buffer em torno do
  ponto, usada para auditoria de amostragem (coordenadas IFN de ~11 km).
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

from .features import _coords_in_crs, mapbiomas_class
from .vegetation_mask import (AGRICULTURE_CLASSES, MOSAIC_CLASSES,
                              NATURAL_CLASSES, PASTURE_CLASSES,
                              VEGETATION_CLASSES)

#: Colunas novas da trajetória causal (não incluem as 6 `mb_*` históricas já
#: presentes em `static`).
TRAJECTORY_COLUMNS = (
    "mb_forest_frac", "mb_savanna_frac", "mb_pasture_frac",
    "mb_natural_frac", "mb_vegetation_frac", "mb_domain_frac",
    "mb_class_tm1", "mb_class_tm2", "mb_class_tm3", "mb_class_tm5",
)


def history_trajectory_features(
    series: np.ndarray,
    years: Iterable[int],
    current_year: int,
) -> dict[str, np.ndarray]:
    """Resumos causais de uma série anual de classes MapBiomas.

    ``series`` tem forma ``(n_anos, n_pontos)`` e deve conter apenas anos
    anteriores ao ano da observação (tipicamente 2007..ano-1). As frações usam
    o número de anos disponíveis; as classes recentes ``mb_class_tmk`` são NaN
    quando o ano ``current_year - k`` não está na janela.
    """
    years = [int(y) for y in years]
    arr = np.asarray(series, dtype="float64")
    if arr.ndim == 1:
        arr = arr[None, :]
    n = arr.shape[1] if arr.ndim == 2 else 0
    if arr.ndim != 2 or arr.shape[0] == 0 or n == 0:
        return {name: np.full(n if n else 0, np.nan, dtype="float64")
                for name in TRAJECTORY_COLUMNS}
    years = years[: arr.shape[0]]
    n_years = arr.shape[0]

    forest = (arr == 3).sum(axis=0)
    savanna = (arr == 4).sum(axis=0)
    pasture = (arr == 15).sum(axis=0)
    natural = np.isin(arr, list(NATURAL_CLASSES)).sum(axis=0)
    vegetation = np.isin(arr, list(VEGETATION_CLASSES)).sum(axis=0)
    domain = np.isin(arr, [3, 4]).sum(axis=0)

    out: dict[str, np.ndarray] = {
        "mb_forest_frac": forest / float(n_years),
        "mb_savanna_frac": savanna / float(n_years),
        "mb_pasture_frac": pasture / float(n_years),
        "mb_natural_frac": natural / float(n_years),
        "mb_vegetation_frac": vegetation / float(n_years),
        "mb_domain_frac": domain / float(n_years),
    }
    index = {year: i for i, year in enumerate(years)}
    for k in (1, 2, 3, 5):
        name = f"mb_class_tm{k}"
        year = int(current_year) - k
        if year in index:
            out[name] = arr[index[year]].astype("float64")
        else:
            out[name] = np.full(n, np.nan, dtype="float64")
    return out


def mapbiomas_history_trajectory(
    mapbiomas_dir: str | Path,
    lon: np.ndarray,
    lat: np.ndarray,
    year: int,
    *,
    start_year: int = 2007,
) -> dict[str, np.ndarray]:
    """Trajetória causal (2007..year-1) para vetores de pontos."""
    lon = np.asarray(lon, dtype="float64")
    lat = np.asarray(lat, dtype="float64")
    end = int(year) - 1
    if end < start_year or not len(lon):
        zeros = np.zeros(len(lon), dtype="float64")
        out = {name: zeros.copy() for name in TRAJECTORY_COLUMNS}
        for name in ("mb_class_tm1", "mb_class_tm2", "mb_class_tm3", "mb_class_tm5"):
            out[name][:] = np.nan
        return out
    years = list(range(start_year, end + 1))
    series = np.stack([
        mapbiomas_class(mapbiomas_dir, y, lon, lat).astype("float64")
        for y in years
    ])
    return history_trajectory_features(series, years, int(year))


def mapbiomas_buffer_composition(
    mapbiomas_dir: str | Path,
    year: int,
    lon: np.ndarray,
    lat: np.ndarray,
    *,
    half_m: float = 500.0,
) -> pd.DataFrame:
    """Composição de classes MapBiomas num buffer quadrado de ``half_m``.

    Retorna, por ponto: classe majoritária e fração, frações por grupo de
    vegetação, fração de pixels válidos e contagem de pixels válidos. Valores
    <= 0 (nodata/0 do MapBiomas) são ignorados. A janela inclui o ponto.
    """
    lon = np.asarray(lon, dtype="float64")
    lat = np.asarray(lat, dtype="float64")
    n = len(lon)
    columns = [
        "buf_majority_class", "buf_majority_frac", "buf_valid_frac",
        "buf_n_valid", "buf_forest_frac", "buf_savanna_frac",
        "buf_pasture_frac", "buf_agriculture_frac", "buf_mosaic_frac",
        "buf_natural_frac", "buf_vegetation_frac",
    ]
    rows = np.full((n, len(columns)), np.nan, dtype="float64")
    if n == 0:
        return pd.DataFrame(columns=columns)
    path = Path(mapbiomas_dir) / f"mapbiomas_col11_{int(year)}.tif"
    with rasterio.open(path) as ds:
        coords = _coords_in_crs(lon, lat, ds.crs)
        px_x, px_y = abs(ds.transform.a), abs(ds.transform.e)
        for i, (x, y) in enumerate(coords):
            if ds.crs.is_geographic:
                mx = px_x * 111_320.0 * np.cos(np.deg2rad(lat[i]))
                my = px_y * 110_574.0
            else:
                mx, my = px_x, px_y
            hx = max(1, int(round(half_m / max(mx, 1e-12))))
            hy = max(1, int(round(half_m / max(my, 1e-12))))
            col, row = (~ds.transform) @ (x, y)
            win = Window(int(col) - hx, int(row) - hy, 2 * hx + 1, 2 * hy + 1)
            arr = ds.read(1, window=win, boundless=True, masked=True)
            data = np.ma.filled(arr.astype("float64"), np.nan)
            data = data[np.isfinite(data)]
            data = data[data > 0]
            values = data.astype("int64")
            total = (2 * hx + 1) * (2 * hy + 1)
            n_valid = len(values)
            rows[i, 2] = n_valid / float(total)
            rows[i, 3] = n_valid
            if n_valid == 0:
                continue
            uniq, counts = np.unique(values, return_counts=True)
            majority = uniq[int(np.argmax(counts))]
            rows[i, 0] = majority
            rows[i, 1] = counts.max() / float(n_valid)
            rows[i, 4] = np.isin(values, [3, 6, 49]).mean()
            rows[i, 5] = (values == 4).mean()
            rows[i, 6] = np.isin(values, list(PASTURE_CLASSES)).mean()
            rows[i, 7] = np.isin(values, list(AGRICULTURE_CLASSES)).mean()
            rows[i, 8] = np.isin(values, list(MOSAIC_CLASSES)).mean()
            rows[i, 9] = np.isin(values, list(NATURAL_CLASSES)).mean()
            rows[i, 10] = np.isin(values, list(VEGETATION_CLASSES)).mean()
    return pd.DataFrame(rows, columns=columns)
