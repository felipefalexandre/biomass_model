"""Benchmark de um mapa de AGB do modelo contra um mapa de referencia (benchmark global).

Le uma janela da referencia (EPSG:4326), reprojeta para a grade do mapa e compara com a AGB
do modelo apenas onde a classe e 3/4. Gera PNG e CSV/JSON de metricas + a referencia reprojetada.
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
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.windows import from_bounds


def _metrics(o, p):
    o = np.asarray(o, float); p = np.asarray(p, float)
    r = p - o
    ss = np.sum((o - o.mean()) ** 2)
    return {"n": int(len(o)), "bias": float(r.mean()),
            "rmse": float(np.sqrt((r ** 2).mean())),
            "mae": float(np.abs(r).mean()),
            "r2": float(1 - np.sum(r ** 2) / ss) if ss > 0 else np.nan,
            "pearson": float(np.corrcoef(o, p)[0, 1]) if len(o) > 2 else np.nan,
            "spearman": float(pd.Series(o).corr(pd.Series(p), method="spearman"))
            if len(o) > 2 else np.nan,
            "ref_mean": float(o.mean()), "pred_mean": float(p.mean()),
            "ref_median": float(np.median(o)), "pred_median": float(np.median(p))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--map", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-tif", required=True)
    ap.add_argument("--label", default="referencia")
    args = ap.parse_args()

    with rasterio.open(args.map) as ds:
        mb = ds.bounds; map_crs = ds.crs; shape = (ds.height, ds.width)
        transform = ds.transform
        agbd = ds.read(1, masked=True).filled(np.nan)
        cls = ds.read(6, masked=True).filled(np.nan)
        deg = ds.read(5, masked=True).filled(np.nan)
        state = (ds.read(10, masked=True).filled(np.nan) if ds.count >= 10
                 else np.zeros(shape, dtype="float32"))
    to_wgs = Transformer.from_crs(map_crs, "EPSG:4326", always_xy=True)
    xs, ys = to_wgs.transform([mb.left, mb.right, mb.left, mb.right],
                              [mb.bottom, mb.bottom, mb.top, mb.top])
    w, s, e, n = min(xs), min(ys), max(xs), max(ys)

    with rasterio.open(args.reference) as ref:
        ref_res = abs(ref.res[0])
        win = from_bounds(w, s, e, n, transform=ref.transform).round()
        arr = ref.read(1, window=win, masked=True).filled(np.nan).astype("float32")
        src_transform = rasterio.windows.transform(win, ref.transform)
        src_crs = ref.crs
    on_grid = np.full(shape, np.nan, dtype="float32")
    reproject(source=arr, destination=on_grid, src_transform=src_transform, src_crs=src_crs,
              dst_transform=transform, dst_crs=map_crs, src_nodata=np.nan, dst_nodata=np.nan,
              resampling=Resampling.bilinear)

    forest = np.isfinite(on_grid) & np.isfinite(agbd) & np.isin(cls, [3, 4])
    not_deg = forest & ~(deg > 0.5)
    intact = forest & (state == 1)
    deg_est = forest & (state == 2)
    ref_valid = np.isfinite(on_grid)
    summary = {
        "reference": str(args.reference), "reference_res_deg": ref_res,
        "reference_res_m_approx": float(ref_res * 111_320.0),
        "map": str(args.map), "n_pixels_map": int(agbd.size),
        "map_valid_pixels": int(np.isfinite(agbd).sum()),
        "reference_valid_pixels": int(ref_valid.sum()),
        "coverage_map_over_reference": float(np.isfinite(agbd[ref_valid]).mean())
        if ref_valid.any() else None,
        "reference_mean_all_valid": float(on_grid[ref_valid].mean()) if ref_valid.any() else None,
        "reference_median_all_valid": float(np.median(on_grid[ref_valid])) if ref_valid.any() else None,
        "n_overlap_forest": int(forest.sum()),
        "n_overlap_forest_not_degraded": int(not_deg.sum()),
        "n_intact": int(intact.sum()),
        "n_degraded_estimated": int(deg_est.sum()),
        "metrics_forest": _metrics(on_grid[forest], agbd[forest]) if forest.any() else {},
        "metrics_forest_not_degraded": _metrics(on_grid[not_deg], agbd[not_deg]) if not_deg.any() else {},
        "metrics_intact": _metrics(on_grid[intact], agbd[intact]) if intact.any() else {},
        "metrics_degraded_estimated": _metrics(on_grid[deg_est], agbd[deg_est]) if deg_est.any() else {},
        "note": ("benchmark: referencia global vs mapa do modelo, PAREADO nos mesmos pixels; "
                 "coverage_map_over_reference mostra quanto da area da referencia o mapa cobre; "
                 "nao e validacao"),
    }
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"label": args.label, "n": summary["n_overlap_forest"],
                   **summary["metrics_forest"]}]).to_csv(out_csv, index=False)
    out_csv.with_suffix(".json").write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                            encoding="utf-8")
    # referencia reprojetada para QGIS
    Path(args.out_tif).parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(args.out_tif, "w", driver="GTiff", width=shape[1], height=shape[0],
                       count=1, dtype="float32", crs=map_crs, transform=transform,
                       nodata=np.nan, compress="deflate") as dst:
        dst.write(on_grid, 1)

    fig, axes = plt.subplots(2, 2, figsize=(13, 10))
    ax = axes[0, 0]
    im = ax.imshow(on_grid, cmap="viridis", vmin=0, vmax=320)
    ax.set_title(f"{args.label} (~{ref_res*111320:.0f} m) reprojetado"); ax.set_xticks([]); ax.set_yticks([])
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02, label="Mg/ha")
    ax = axes[0, 1]
    im = ax.imshow(agbd, cmap="viridis", vmin=0, vmax=320)
    ax.set_title("Modelo AGB (30 m)"); ax.set_xticks([]); ax.set_yticks([])
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02, label="Mg/ha")
    ax = axes[1, 0]
    ax.scatter(on_grid[forest], agbd[forest], s=4, alpha=0.3, color="#2b6cb0")
    ax.scatter(on_grid[deg_est], agbd[deg_est], s=6, alpha=0.55, color="#dd6b20",
               label="degradado (estimado)")
    ax.legend(fontsize=8)
    lim = [0, max(320, float(np.nanmax(on_grid[forest])) if forest.any() else 320)]
    ax.plot(lim, lim, "k--", lw=1); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel(f"{args.label} (Mg/ha)"); ax.set_ylabel("Modelo (Mg/ha)")
    ax.set_title("Dispersão (pixels de floresta)"); ax.grid(alpha=0.25)
    ax = axes[1, 1]; ax.axis("off")
    m = summary["metrics_forest"]
    mi = summary.get("metrics_intact", {})
    md = summary.get("metrics_degraded_estimated", {})
    txt = (f"Pixels floresta: {summary['n_overlap_forest']}\n"
           f"Cobertura do mapa: {summary['coverage_map_over_reference']*100:.1f}%\n"
           f"{args.label} toda área: {summary['reference_mean_all_valid']:.1f}\n"
           f"{args.label} pareado: {m.get('ref_mean', float('nan')):.1f}\n"
           f"Modelo médio: {m.get('pred_mean', float('nan')):.1f}\n"
           f"viés: {m.get('bias', float('nan')):+.1f}\n"
           f"RMSE: {m.get('rmse', float('nan')):.1f}\n"
           f"MAE: {m.get('mae', float('nan')):.1f}\n"
           f"R2: {m.get('r2', float('nan')):.2f}\n"
           f"Spearman: {m.get('spearman', float('nan')):.2f}\n\n"
           f"Intactos: n={summary.get('n_intact', 0)} viés {mi.get('bias', float('nan')):+.1f}\n"
           f"Degradados: n={summary.get('n_degraded_estimated', 0)} viés {md.get('bias', float('nan')):+.1f}\n\n"
           "Benchmark pareado (não é validação de campo)")
    ax.text(0.02, 0.98, txt, va="top", fontsize=11, family="monospace"); ax.set_title("Resumo")
    fig.suptitle(f"Benchmark: {args.label} vs mapa do modelo (PAR, 5 km)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png = Path(args.out_png); out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=160, facecolor="white")
    plt.close(fig)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("PNG:", out_png, "| CSV:", out_csv, "| TIF:", args.out_tif)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
