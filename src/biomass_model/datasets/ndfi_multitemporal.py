"""NDFI multi-temporal a partir de Sentinel-2.

Para cada cena do periodo (por padrao a estacao seca), calcula o NDFI por SMA e reduz a
pilha com uma estatistica robusta (percentil 10, mediana ou minimo). O percentil baixo
captura dano de dossel sem depender de uma unica data e sem a diluicao da mediana anual.

Uso tipico:
  python -m biomass_model.cli s2-ndfi --lon -47.529 --lat -3.316 --year 2018 \
    --out ndfi_par21.tif --stat p10 --min-obs 2

Saida: raster float32 de NDFI (-1..1) + JSON de metadados.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.enums import Resampling

from ..manifest import build_manifest, write_manifest
from ..ndfi import ndfi_from_fractions, reduce_ndfi, sma_fractions
from .s2 import (ACCOUNT, BANDS, LICENSE, SCL_BAD, _read_band, _window_for_items,
                 search_items)


def fetch_ndfi(
    lon: float,
    lat: float,
    year: int,
    out: str | Path,
    *,
    start: str | None = None,
    end: str | None = None,
    size: int = 128,
    max_items: int = 20,
    max_cloud: float = 60.0,
    stat: str = "median",
    min_obs: int = 2,
    manifest: bool = True,
) -> dict[str, Any]:
    """NDFI multi-temporal (SMA por cena + reducao robusta) para o periodo."""
    start = start or f"{year}-06-01"
    end = end or f"{year}-10-31"
    items = search_items(lon, lat, start, end, size=size, max_cloud=max_cloud,
                         max_items=max(50, max_items * 3))
    if not items:
        raise RuntimeError(f"nenhuma cena S2 em {start}..{end}")
    tile = items[0].id.split("_")[1]
    items = [it for it in items if it.id.split("_")[1] == tile][:max_items]
    if not items:
        raise RuntimeError("nenhuma cena S2 da mesma tile apos o filtro")

    _, bounds, crs, transform = _window_for_items(items, lon, lat, size)

    def stack(name: str, resampling: Resampling) -> np.ndarray:
        layers = []
        for item in items:
            with rasterio.open(item.assets[name].href) as ds:
                layers.append(_read_band(ds, bounds, size, resampling))
        return np.stack(layers)

    scl = stack("scl", Resampling.nearest).astype("uint8")
    valid = ~np.isin(scl, list(SCL_BAD))
    refl = np.stack([stack(b, Resampling.bilinear) for b in BANDS], axis=1)  # (n,6,h,w)
    n = len(items)
    scene = np.full((n, size, size), np.nan, dtype="float32")
    for k in range(n):
        r = refl[k].reshape(len(BANDS), -1).astype("float64")
        v = valid[k].reshape(-1)
        if not np.any(v):
            continue
        vals = np.full(r.shape[1], np.nan, dtype="float64")
        vals[v] = ndfi_from_fractions(sma_fractions(r[:, v]))
        scene[k] = vals.reshape(size, size)
    ndfi = reduce_ndfi(scene, stat=stat, min_obs=min_obs)

    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff", "width": size, "height": size, "count": 1,
        "dtype": "float32", "crs": crs, "transform": transform,
        "compress": "deflate", "tiled": True, "blockxsize": 512,
        "blockysize": 512, "nodata": np.nan,
    }
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(ndfi.astype("float32"), 1)
        dst.set_band_description(1, f"ndfi_{stat}")

    valid_count = np.isfinite(scene.reshape(n, -1)).sum(axis=0).reshape(size, size)
    meta = {
        "lon": lon, "lat": lat, "year": year, "start": start, "end": end,
        "size_px": size, "tile": tile, "crs": str(crs), "stat": stat,
        "min_obs": int(min_obs), "n_scenes": n,
        "median_valid_obs": float(np.nanmedian(valid_count)),
        "items": [it.id for it in items],
        "source": items[0].assets["red"].href,
    }
    meta_path = out_path.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    if manifest:
        write_manifest(build_manifest(
            "s2_ndfi",
            {"lon": lon, "lat": lat, "year": year, "start": start, "end": end,
             "stat": stat, "min_obs": min_obs, "items": meta["items"]},
            [out_path, meta_path], license=LICENSE, account=ACCOUNT,
            source=meta["source"],
        ))
    return {"path": str(out_path), "meta": str(meta_path), **meta}
