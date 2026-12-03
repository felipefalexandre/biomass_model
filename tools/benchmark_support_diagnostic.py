"""Diagnostico de suporte/pareamento dos benchmarks (EBA e GEDI).

Pergunta: os vieses reportados sao reais ou artefato de (a) comparar populacoes diferentes
(pontos com e sem dado) ou (b) suporte incompativel (EBA ~250 m vs mapa 30 m)?

Saidas:
  - EBA: pareado 30 m, EBA em suporte nativo (~250 m) com o nosso mapa agregado, e cobertura
    do nosso mapa sobre a area valida do EBA.
  - GEDI: pareado por footprint + decomposicao da media GEDI nos pontos cobertos vs excluidos.
  - 3 vias: EBA x GEDI x modelo NOS MESMOS footprints (apples-to-apples entre as referencias).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.windows import from_bounds

from biomass_model.features import sample_raster

MAP = "data/processed/validation_base/par2018_agb_5km_degrad.tif"
EBA = "data/raw/references/eba/biomass_Mgha_WGS84.tif"
GEDI = "data/processed/benchmark/gedi_par_5km.csv"
OUT = Path("data/reference/benchmark/diagnostico_suporte.json")


def _metrics(o, p):
    o = np.asarray(o, float); p = np.asarray(p, float)
    r = p - o
    ss = np.sum((o - o.mean()) ** 2)
    return {
        "n": int(len(o)),
        "obs_mean": float(o.mean()), "pred_mean": float(p.mean()),
        "bias": float(r.mean()),
        "rmse": float(np.sqrt((r ** 2).mean())),
        "mae": float(np.abs(r).mean()),
        "r2": float(1 - np.sum(r ** 2) / ss) if ss > 0 else float("nan"),
        "pearson": float(np.corrcoef(o, p)[0, 1]) if len(o) > 2 else float("nan"),
        "spearman": float(pd.Series(o).corr(pd.Series(p), method="spearman"))
        if len(o) > 2 else float("nan"),
    }


def _read_map():
    with rasterio.open(MAP) as ds:
        agbd = ds.read(1, masked=True).filled(np.nan).astype("float64")
        cls = ds.read(6, masked=True).filled(np.nan)
        deg = ds.read(5, masked=True).filled(np.nan)
        state = (ds.read(10, masked=True).filled(np.nan) if ds.count >= 10
                 else np.zeros((ds.height, ds.width)))
        transform, crs, bounds = ds.transform, ds.crs, ds.bounds
        shape = (ds.height, ds.width)
    return agbd, cls, deg, state, transform, crs, bounds, shape


def _read_eba_window(crs, bounds):
    to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    xs, ys = to_wgs.transform(
        [bounds.left, bounds.right, bounds.left, bounds.right],
        [bounds.bottom, bounds.bottom, bounds.top, bounds.top])
    w, s, e, n = min(xs), min(ys), max(xs), max(ys)
    with rasterio.open(EBA) as ref:
        ref_res_m = abs(ref.res[0]) * 111_320.0
        win = from_bounds(w, s, e, n, transform=ref.transform).round()
        eba_native = ref.read(1, window=win, masked=True).filled(np.nan).astype("float64")
        win_transform = rasterio.windows.transform(win, ref.transform)
        ref_crs = ref.crs
    return eba_native, win_transform, ref_crs, ref_res_m


def _sample_native(arr, transform, lon, lat):
    """Amostra vizinho-mais-proximo de um array nativo (transform geografico)."""
    col = np.floor((np.asarray(lon) - transform.c) / transform.a).astype(int)
    row = np.floor((np.asarray(lat) - transform.f) / transform.e).astype(int)
    inside = ((row >= 0) & (row < arr.shape[0])
              & (col >= 0) & (col < arr.shape[1]))
    out = np.full(len(lon), np.nan, dtype="float64")
    out[inside] = arr[row[inside], col[inside]]
    return out


def diagnostico_eba(agbd, cls, state, transform, crs, bounds, shape,
                    eba_native, win_transform, ref_crs, ref_res_m):
    # (1) EBA reprojetado para a grade 30 m (bilinear) = comparacao pareada pixel a pixel
    eba_on_30 = np.full(shape, np.nan, dtype="float32")
    reproject(source=eba_native.astype("float32"), destination=eba_on_30,
              src_transform=win_transform, src_crs=ref_crs,
              dst_transform=transform, dst_crs=crs,
              src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.bilinear)

    forest = np.isfinite(agbd) & np.isin(cls, [3, 4])
    paired30 = forest & np.isfinite(eba_on_30)
    eba_all_30 = np.isfinite(eba_on_30)
    intact = paired30 & (np.asarray(state) == 1)
    deg_est = paired30 & (np.asarray(state) == 2)

    # (2) EBA no suporte nativo (~250 m): agregar o nosso mapa para a grade do EBA
    agbd0 = np.where(np.isfinite(agbd), agbd, 0.0).astype("float32")
    valid_f = np.isfinite(agbd).astype("float32")
    sum_w = np.zeros(eba_native.shape, dtype="float32")
    cnt_w = np.zeros(eba_native.shape, dtype="float32")
    reproject(source=agbd0, destination=sum_w, src_transform=transform, src_crs=crs,
              dst_transform=win_transform, dst_crs=ref_crs, resampling=Resampling.average)
    reproject(source=valid_f, destination=cnt_w, src_transform=transform, src_crs=crs,
              dst_transform=win_transform, dst_crs=ref_crs, resampling=Resampling.average)
    with np.errstate(invalid="ignore", divide="ignore"):
        our_mean_native = np.where(cnt_w > 0, sum_w / cnt_w, np.nan)

    native_metrics = {}
    for frac in (0.5, 0.8):
        sel = (np.isfinite(eba_native) & np.isfinite(our_mean_native) & (cnt_w >= frac))
        native_metrics[f"frac{int(frac*100)}"] = (
            {"valid_fraction_min": frac, **_metrics(eba_native[sel], our_mean_native[sel])}
            if sel.any() else {"n": 0, "valid_fraction_min": frac})

    eba_valid = eba_native[np.isfinite(eba_native)]
    return {
        "eba_res_m_aprox": ref_res_m,
        "n_eba_native_cells": int(eba_native.size),
        "eba_native_valid": int(np.isfinite(eba_native).sum()),
        "n_30m_eba_valid": int(eba_all_30.sum()),
        "cobertura_nosso_sobre_eba": float(np.isfinite(agbd[eba_all_30]).mean()),
        "eba_mean_toda_area_valida": float(eba_valid.mean()),
        "eba_median_toda_area_valida": float(np.median(eba_valid)),
        "pareado_30m": _metrics(eba_on_30[paired30], agbd[paired30]),
        "pareado_intact": _metrics(eba_on_30[intact], agbd[intact]) if intact.any() else {},
        "pareado_degraded": _metrics(eba_on_30[deg_est], agbd[deg_est]) if deg_est.any() else {},
        "pareado_nativo_250m": native_metrics,
        "nota": ("pareado_30m compara os MESMOS pixels; pareado_nativo agrega o mapa 30m "
                 "ao suporte do EBA. EBA e benchmark, nao campo."),
    }


def diagnostico_gedi(agbd, eba_native, win_transform):
    g = pd.read_csv(GEDI)
    lon = g["lon_lowestmode"].to_numpy(float)
    lat = g["lat_lowestmode"].to_numpy(float)
    vals = sample_raster(MAP, lon, lat, indexes=[1, 4, 5, 6, 10], resampling=Resampling.nearest)
    g["our_agbd"] = vals[:, 0]
    g["our_ndfi"] = vals[:, 1]
    g["our_degraded"] = vals[:, 2]
    g["our_class"] = vals[:, 3]
    g["our_state"] = vals[:, 4]
    g["eba_agbd"] = _sample_native(eba_native, win_transform, lon, lat)

    gedi_ok = np.isfinite(g["agbd"]) & (g["agbd"] >= 0)
    our_ok = np.isfinite(g["our_agbd"])
    paired = gedi_ok & our_ok
    excluded = gedi_ok & ~our_ok
    forest = paired & g["our_class"].isin([3, 4])
    degrade0 = forest & g["degrade_zero"].astype(bool)
    intact = paired & (g["our_state"] == 1)
    deg_est = paired & (g["our_state"] == 2)

    model_valid_mean = float(np.nanmean(agbd[np.isfinite(agbd)]))

    # 3 vias nos MESMOS footprints (GEDI x EBA x modelo), so onde os tres existem
    three = paired & np.isfinite(g["eba_agbd"])
    three_metrics = {
        "n": int(three.sum()),
        "eba_vs_gedi": _metrics(g.loc[three, "agbd"], g.loc[three, "eba_agbd"]),
        "eba_vs_modelo": _metrics(g.loc[three, "eba_agbd"], g.loc[three, "our_agbd"]),
        "gedi_vs_modelo": _metrics(g.loc[three, "agbd"], g.loc[three, "our_agbd"]),
        "means": {
            "gedi": float(g.loc[three, "agbd"].mean()),
            "eba": float(g.loc[three, "eba_agbd"].mean()),
            "modelo": float(g.loc[three, "our_agbd"].mean()),
        },
    }

    g.to_csv("data/reference/benchmark/benchmark_gedi_pareado.csv", index=False,
             encoding="utf-8")
    return {
        "n_footprints": int(len(g)),
        "n_gedi_valid": int(gedi_ok.sum()),
        "n_pareado": int(paired.sum()),
        "n_excluido_pelo_mapa": int(excluded.sum()),
        "gedi_mean_todos_validos": float(g.loc[gedi_ok, "agbd"].mean()),
        "gedi_mean_pareado": float(g.loc[paired, "agbd"].mean()),
        "gedi_mean_excluido": float(g.loc[excluded, "agbd"].mean()) if excluded.any() else None,
        "gedi_median_excluido": float(g.loc[excluded, "agbd"].median()) if excluded.any() else None,
        "model_mean_no_mapa_todo": model_valid_mean,
        "model_mean_nos_footprints": float(g.loc[paired, "our_agbd"].mean()),
        "pareado": _metrics(g.loc[paired, "agbd"], g.loc[paired, "our_agbd"]),
        "pareado_intact": _metrics(g.loc[intact, "agbd"], g.loc[intact, "our_agbd"])
        if intact.any() else {},
        "pareado_degraded": _metrics(g.loc[deg_est, "agbd"], g.loc[deg_est, "our_agbd"])
        if deg_est.any() else {},
        "pareado_forest_degrade0": _metrics(g.loc[degrade0, "agbd"], g.loc[degrade0, "our_agbd"]),
        "tres_vias_mesmos_footprints": three_metrics,
        "nota": "todos os meandros usam os MESMOS footprints do conjunto indicado",
    }


def main() -> int:
    global MAP, OUT
    import argparse

    ap = argparse.ArgumentParser(description="diagnostico de pareamento/suporte dos benchmarks")
    ap.add_argument("--map", default=MAP)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    MAP = args.map
    OUT = Path(args.out)

    agbd, cls, deg, state, transform, crs, bounds, shape = _read_map()
    eba_native, win_transform, ref_crs, ref_res_m = _read_eba_window(crs, bounds)
    out = {
        "map": MAP,
        "map_valid_pixels": int(np.isfinite(agbd).sum()),
        "eba": diagnostico_eba(agbd, cls, state, transform, crs, bounds, shape,
                               eba_native, win_transform, ref_crs, ref_res_m),
        "gedi": diagnostico_gedi(agbd, eba_native, win_transform),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    print("\nJSON:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
