"""Gera um relatorio visual do Produto C (mapas AGB/NDFI/mascara + histograma) e CSV resumo.

Uso:
  python tools/make_product_report.py \
    --degraded-map data/processed/validation_base/par21_agb_map_mt50_v2.tif \
    --intact-map data/processed/validation_base/par2018_agb_map_mt50_v2.tif \
    --degraded-json data/processed/validation_base/par21_produtoC.json \
    --intact-json data/processed/validation_base/par2018_produtoC.json \
    --out-png docs/figuras/produto_c_ndfi.png \
    --out-csv data/processed/validation_base/produto_c_resumo.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio


def _read(path):
    with rasterio.open(path) as ds:
        agbd = ds.read(1, masked=True).filled(np.nan)
        ndfi = ds.read(4, masked=True).filled(np.nan) if ds.count >= 4 else None
        deg = ds.read(5, masked=True).filled(np.nan) if ds.count >= 5 else None
    return agbd, ndfi, deg


def _panel(ax, arr, title, cmap, vmin=None, vmax=None, cbar_label=""):
    im = ax.imshow(arr, cmap=cmap, vmin=vmin, vmax=vmax)
    ax.set_title(title, fontsize=9)
    ax.set_xticks([]); ax.set_yticks([])
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02, label=cbar_label)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--degraded-map", required=True)
    ap.add_argument("--intact-map", required=True)
    ap.add_argument("--degraded-json", required=True)
    ap.add_argument("--intact-json", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    args = ap.parse_args()

    rows = []
    fig, axes = plt.subplots(2, 4, figsize=(16, 8))
    for i, (tag, mp, js) in enumerate([
        ("Degradada (PAR_A01_21)", args.degraded_map, args.degraded_json),
        ("Integra (centro)", args.intact_map, args.intact_json),
    ]):
        agbd, ndfi, deg = _read(mp)
        _panel(axes[i, 0], agbd, f"{tag} - AGB (Mg/ha)", "viridis", 0, 320, "Mg/ha")
        if ndfi is not None:
            _panel(axes[i, 1], ndfi, "NDFI multi-temporal (median)", "RdYlGn", -0.2, 1.0, "NDFI")
        if deg is not None:
            _panel(axes[i, 2], deg, "Mascara de degradacao (1=excluido)", "Reds", 0, 1, "")
        valid = agbd[np.isfinite(agbd)]
        axes[i, 3].hist(valid, bins=30, color="#2c5282", alpha=0.85)
        axes[i, 3].set_title(f"{tag} - histograma AGB", fontsize=9)
        axes[i, 3].set_xlabel("AGB (Mg/ha)"); axes[i, 3].set_ylabel("pixels")
        axes[i, 3].grid(axis="y", alpha=0.25)

        r = json.loads(Path(js).read_text(encoding="utf-8"))
        map_json = Path(mp).with_suffix(".json")
        threshold = None
        if map_json.exists():
            threshold = json.loads(map_json.read_text(encoding="utf-8")).get("ndfi_threshold")
        rows.append({
            "area": tag,
            "polygon_area_ha": r["polygon_area_ha"],
            "area_analyzed_ha": r["area_analyzed_ha"],
            "analyzed_fraction": r["analyzed_fraction"],
            "degraded_area_ha": r["degraded_area_ha"],
            "degraded_fraction": r["degraded_fraction"],
            "outside_domain_class_ha": r["excluded_by_reason_ha"]["outside_domain_class"],
            "outside_aoa_ha": r["excluded_by_reason_ha"]["outside_aoa"],
            "nodata_or_cloud_ha": r["excluded_by_reason_ha"]["nodata_or_cloud"],
            "mean_agbd_mg_ha": r["mean_agbd_mg_ha"],
            "median_agbd_mg_ha": r["median_agbd_mg_ha"],
            "total_mg": r["total_mg"],
            "total_tg": r["total_tg"],
            "ci90_total_lo_mg": r["ci90_total_mg"][0],
            "ci90_total_hi_mg": r["ci90_total_mg"][1],
            "n_cells": r["n_cells"],
            "n_blocks": r["n_blocks"],
            "ndfi_threshold": threshold,
        })

    fig.suptitle("Produto C - AGB com mascara de degradacao por NDFI (PAR 2018, 30 m)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png = Path(args.out_png); out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=170, facecolor="white")
    plt.close(fig)

    table = pd.DataFrame(rows)
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_csv, index=False, encoding="utf-8")
    print(table.to_string(index=False))
    print("PNG:", out_png)
    print("CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
