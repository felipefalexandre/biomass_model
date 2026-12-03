"""Metricas estruturais de LiDAR/GEDI (altura, cobertura, complexidade).

Usadas para avaliacao/estratificacao e como challenger estrutural — nunca como target.
Ver ADR-0022/0027 e docs/101.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

#: Altura minima (m) para contar como dossel na cobertura.
CANOPY_THRESHOLD_M = 2.0


def chm_metrics(chm: np.ndarray, valid: np.ndarray | None = None,
                height_threshold: float = CANOPY_THRESHOLD_M) -> dict[str, float]:
    """Metricas estruturais a partir de um CHM (altura de dossel, m).

    Zeros contam como solo exposto (entram nos percentis e na fracao de lacuna).
    """
    z = np.asarray(chm, dtype="float64")
    mask = np.isfinite(z) if valid is None else (np.isfinite(z) & np.asarray(valid, bool))
    v = z[mask]
    if v.size == 0:
        return {"n": 0, "cover": np.nan, "gap_fraction": np.nan,
                "height_p50": np.nan, "height_p75": np.nan, "height_p90": np.nan,
                "height_p95": np.nan, "height_p98": np.nan, "height_max": np.nan,
                "height_mean": np.nan}
    cover = float(np.mean(v >= height_threshold))
    return {
        "n": int(v.size),
        "cover": cover,
        "gap_fraction": float(1.0 - cover),
        "height_p50": float(np.percentile(v, 50)),
        "height_p75": float(np.percentile(v, 75)),
        "height_p90": float(np.percentile(v, 90)),
        "height_p95": float(np.percentile(v, 95)),
        "height_p98": float(np.percentile(v, 98)),
        "height_max": float(v.max()),
        "height_mean": float(v.mean()),
    }


def sample_chm_at_points(chm_path: str | Path, lon, lat, half_m: float = 15.0,
                         height_threshold: float = CANOPY_THRESHOLD_M) -> pd.DataFrame:
    """Amostra metricas de um CHM numa janela ``half_m`` em torno de cada ponto."""
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window

    lon = np.atleast_1d(np.asarray(lon, dtype="float64"))
    lat = np.atleast_1d(np.asarray(lat, dtype="float64"))
    rows = []
    with rasterio.open(chm_path) as ds:
        to_crs = Transformer.from_crs("EPSG:4326", ds.crs, always_xy=True)
        x, y = to_crs.transform(lon, lat)
        px = abs(ds.transform.a)
        py = abs(ds.transform.e)
        for xi, yi in zip(x, y):
            hx = max(1, int(round(half_m / px)))
            hy = max(1, int(round(half_m / py)))
            col, row = (~ds.transform) @ (xi, yi)
            win = Window(int(col) - hx, int(row) - hy, 2 * hx + 1, 2 * hy + 1)
            arr = ds.read(1, window=win, boundless=True, masked=True)
            rows.append(chm_metrics(np.ma.filled(arr, np.nan).astype("float64"),
                                    height_threshold=height_threshold))
    return pd.DataFrame(rows)


def _local_xy(lon, lat):
    lon = np.asarray(lon, dtype="float64")
    lat = np.asarray(lat, dtype="float64")
    x = lon * 111_320.0 * np.cos(np.deg2rad(lat))
    y = lat * 111_320.0
    return x, y


def clean_gedi_l2(table: pd.DataFrame, fill_value: float = -9000.0) -> pd.DataFrame:
    """Trata fill (-9999) e converte alturas relativas de cm para m."""
    out = table.copy()
    for col in ("cover", "pai", "fhd_normal", "cover_z", "pai_z"):
        if col in out.columns:
            out.loc[out[col] <= fill_value, col] = np.nan
    for col in [c for c in out.columns if c.startswith("rh") and c[2:].isdigit()]:
        values = pd.to_numeric(out[col], errors="coerce")
        if np.nanmedian(values) > 100.0:  # cm -> m
            out[col] = values / 100.0
    return out


def add_structure_ratios(table: pd.DataFrame, suffix: str = "_mean") -> pd.DataFrame:
    """Razoes verticais (sub-bosque/densidade): rhX/rh98.

    Um `rh50/rh98` alto indica dossel concentrado no topo; baixo indica material
    tambem no sub-bosque (estrutura mais densa/heterogenea).
    """
    out = table.copy()
    top_col = f"rh98{suffix}"
    if top_col not in out.columns:
        return out
    top = pd.to_numeric(out[top_col], errors="coerce").replace(0, np.nan)
    for pct in (10, 25, 50, 75, 90):
        col = f"rh{pct}{suffix}"
        if col in out.columns:
            out[f"rh{pct}_ratio"] = pd.to_numeric(out[col], errors="coerce") / top
    return out


def gedi_metrics_at_points(gedi: pd.DataFrame, points: pd.DataFrame,
                           lon_col: str = "lon", lat_col: str = "lat",
                           radius_m: float = 50.0,
                           metrics: tuple[str, ...] = ("cover", "pai", "fhd_normal",
                                                       "rh25", "rh50", "rh75", "rh90",
                                                       "rh95", "rh98"),
                           ) -> pd.DataFrame:
    """Agrega metricas GEDI (footprints) em torno de cada ponto de campo.

    Usa todos os footprints dentro de ``radius_m``; retorna medias e a contagem.
    """
    glon = gedi["lon_lowestmode"].to_numpy(float)
    glat = gedi["lat_lowestmode"].to_numpy(float)
    gx, gy = _local_xy(glon, glat)
    out = []
    for _, p in points.iterrows():
        px, py = _local_xy([p[lon_col]], [p[lat_col]])
        d = np.hypot(gx - px[0], gy - py[0])
        sel = d <= radius_m
        rec = {"n_footprints": int(sel.sum()),
               "dist_min_m": float(d[sel].min()) if sel.any() else np.nan}
        for m in metrics:
            if m in gedi.columns:
                rec[f"{m}_mean"] = float(np.nanmean(gedi.loc[sel, m])) if sel.any() else np.nan
        out.append(rec)
    return pd.DataFrame(out, index=points.index)
