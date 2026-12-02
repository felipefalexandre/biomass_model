"""Relatorio visual de um mapa de AGB (Produto C) com NDFI e mascara de degradacao."""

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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--map", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    args = ap.parse_args()

    with rasterio.open(args.map) as ds:
        agbd = ds.read(1, masked=True).filled(np.nan)
        ndfi = ds.read(4, masked=True).filled(np.nan)
        deg = ds.read(5, masked=True).filled(np.nan)
    r = json.loads(Path(args.json).read_text(encoding="utf-8"))

    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    im = axes[0, 0].imshow(agbd, cmap="viridis", vmin=0, vmax=320)
    axes[0, 0].set_title("AGB (Mg/ha) - so floresta nao degradada")
    plt.colorbar(im, ax=axes[0, 0], fraction=0.046, pad=0.02, label="Mg/ha")
    im = axes[0, 1].imshow(ndfi, cmap="RdYlGn", vmin=-0.2, vmax=1.0)
    axes[0, 1].set_title("NDFI multi-temporal (median)")
    plt.colorbar(im, ax=axes[0, 1], fraction=0.046, pad=0.02, label="NDFI")
    im = axes[1, 0].imshow(deg, cmap="Reds", vmin=0, vmax=1)
    axes[1, 0].set_title("Mascara de degradacao (1=excluido)")
    plt.colorbar(im, ax=axes[1, 0], fraction=0.046, pad=0.02)
    valid = agbd[np.isfinite(agbd)]
    axes[1, 1].hist(valid, bins=40, color="#2c5282", alpha=0.85)
    axes[1, 1].set_title("Histograma AGB (Mg/ha)")
    axes[1, 1].set_xlabel("AGB (Mg/ha)"); axes[1, 1].set_ylabel("pixels")
    axes[1, 1].grid(axis="y", alpha=0.25)
    for ax in (axes[0, 0], axes[0, 1], axes[1, 0]):
        ax.set_xticks([]); ax.set_yticks([])

    txt = (f"Poligono: {r['polygon_area_ha']:.0f} ha | analisada: {r['area_analyzed_ha']:.0f} ha "
           f"({100*r['analyzed_fraction']:.1f}%)\n"
           f"degradada (NDFI): {r['degraded_area_ha']:.1f} ha ({100*r['degraded_fraction']:.1f}%) | "
           f"fora de classe: {r['excluded_by_reason_ha']['outside_domain_class']:.0f} ha\n"
           f"AGB media: {r['mean_agbd_mg_ha']:.1f} Mg/ha | total: {r['total_mg']:.0f} Mg "
           f"({r['total_tg']:.4f} Tg) | IC90: {r['ci90_total_mg'][0]:.0f}-{r['ci90_total_mg'][1]:.0f} Mg")
    fig.suptitle("Produto C - area de ~5 km (PAR 2018, 30 m)\n" + txt, fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    out_png = Path(args.out_png); out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=160, facecolor="white")
    plt.close(fig)

    row = {"area": "PAR_2018_5km", "polygon_area_ha": r["polygon_area_ha"],
           "area_analyzed_ha": r["area_analyzed_ha"], "analyzed_fraction": r["analyzed_fraction"],
           "degraded_area_ha": r["degraded_area_ha"], "degraded_fraction": r["degraded_fraction"],
           "outside_domain_class_ha": r["excluded_by_reason_ha"]["outside_domain_class"],
           "mean_agbd_mg_ha": r["mean_agbd_mg_ha"], "median_agbd_mg_ha": r["median_agbd_mg_ha"],
           "total_mg": r["total_mg"], "total_tg": r["total_tg"],
           "ci90_lo_mg": r["ci90_total_mg"][0], "ci90_hi_mg": r["ci90_total_mg"][1],
           "n_cells": r["n_cells"], "n_blocks": r["n_blocks"]}
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([row]).to_csv(out_csv, index=False, encoding="utf-8")
    print(json.dumps(row, indent=2, ensure_ascii=False))
    print("PNG:", out_png, "| CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
