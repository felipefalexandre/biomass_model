"""Benchmark: compara o mapa de AGB do modelo com footprints GEDI L4A.

Uso:
  python tools/make_gedi_benchmark.py \
    --map data/processed/validation_base/par2018_agb_5km.tif \
    --gedi data/processed/benchmark/gedi_par_5km.csv \
    --out-png docs/figuras/benchmark_gedi_par5km.png \
    --out-csv data/reference/benchmark/benchmark_gedi_par5km.csv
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

from biomass_model.features import sample_raster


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
            "obs_mean": float(o.mean()), "pred_mean": float(p.mean())}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--map", required=True)
    ap.add_argument("--gedi", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    args = ap.parse_args()

    g = pd.read_csv(args.gedi)
    lon = g["lon_lowestmode"].to_numpy(float)
    lat = g["lat_lowestmode"].to_numpy(float)
    vals = sample_raster(args.map, lon, lat, indexes=[1, 4, 5, 6, 10],
                         resampling=Resampling.nearest)
    g["our_agbd"] = vals[:, 0]
    g["our_ndfi"] = vals[:, 1]
    g["our_degraded"] = vals[:, 2]
    g["our_class"] = vals[:, 3]
    g["our_state"] = vals[:, 4]

    with rasterio.open(args.map) as ds:
        bounds, crs, agbd_map = ds.bounds, ds.crs, ds.read(1, masked=True).filled(np.nan)

    gedi_ok = np.isfinite(g["agbd"]) & (g["agbd"] >= 0)
    our_ok = np.isfinite(g["our_agbd"])
    valid = gedi_ok & our_ok
    forest = valid & g["our_class"].isin([3, 4])
    deg0 = forest & g["degrade_zero"].astype(bool)

    excluded = gedi_ok & ~our_ok
    intact = valid & (g["our_state"] == 1)
    deg_est = valid & (g["our_state"] == 2)
    summary = {
        "n_footprints": int(len(g)),
        "n_gedi_valid": int(gedi_ok.sum()),
        "n_with_model_agb": int(valid.sum()),
        "n_model_excluded": int(excluded.sum()),
        "n_intact": int(intact.sum()),
        "n_degraded_estimated": int(deg_est.sum()),
        "n_degraded": int((g["our_degraded"] > 0.5).sum()),
        "gedi_mean_all_valid": float(g.loc[gedi_ok, "agbd"].mean()),
        "gedi_mean_paired": float(g.loc[valid, "agbd"].mean()) if valid.any() else None,
        "gedi_mean_excluded": float(g.loc[excluded, "agbd"].mean()) if excluded.any() else None,
        "gedi_median_excluded": float(g.loc[excluded, "agbd"].median()) if excluded.any() else None,
        "metrics_all": _metrics(g.loc[valid, "agbd"], g.loc[valid, "our_agbd"]) if valid.any() else {},
        "metrics_forest": _metrics(g.loc[forest, "agbd"], g.loc[forest, "our_agbd"]) if forest.any() else {},
        "metrics_intact": _metrics(g.loc[intact, "agbd"], g.loc[intact, "our_agbd"]) if intact.any() else {},
        "metrics_degraded_estimated": _metrics(g.loc[deg_est, "agbd"], g.loc[deg_est, "our_agbd"])
        if deg_est.any() else {},
        "metrics_forest_degrade0": _metrics(g.loc[deg0, "agbd"], g.loc[deg0, "our_agbd"]) if deg0.any() else {},
        "note": ("benchmark (GEDI L4A 2019-2023) vs mapa 2018; comparacao PAREADA por footprint; "
                 "AGB degradada experimental; nao e validacao de campo"),
    }
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    g.to_csv(out_csv, index=False, encoding="utf-8")
    json_path = out_csv.with_suffix(".json")
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # figura
    to_utm = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    x, y = to_utm.transform(lon, lat)
    fig, axes = plt.subplots(2, 2, figsize=(13, 10))
    ax = axes[0, 0]
    im = ax.imshow(agbd_map, cmap="viridis", extent=[bounds.left, bounds.right, bounds.bottom, bounds.top],
                   origin="upper", vmin=0, vmax=320)
    sc = ax.scatter(x, y, c=g["agbd"], s=10, cmap="magma", edgecolors="none")
    ax.set_title("Mapa AGB (fundo) + GEDI AGBD (pontos)"); ax.set_xticks([]); ax.set_yticks([])
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.02, label="AGB modelo")
    plt.colorbar(sc, ax=ax, fraction=0.046, pad=0.02, label="GEDI AGBD")

    ax = axes[0, 1]
    ax.scatter(g.loc[forest, "agbd"], g.loc[forest, "our_agbd"], s=10, alpha=0.5,
               color="#2b6cb0", label="classe 3/4")
    ax.scatter(g.loc[deg_est, "agbd"], g.loc[deg_est, "our_agbd"], s=14, alpha=0.7,
               color="#dd6b20", label="degradado (estimado)")
    ax.scatter(g.loc[~our_ok & gedi_ok, "agbd"], np.zeros((~our_ok & gedi_ok).sum()),
               s=10, alpha=0.4, color="#c53030", label="excluído pelo modelo")
    lim = [0, max(320, float(g.loc[gedi_ok, "agbd"].max()))]
    ax.plot(lim, lim, "k--", lw=1)
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("GEDI AGBD (Mg/ha)"); ax.set_ylabel("Modelo AGB (Mg/ha)")
    ax.set_title("Dispersão (GEDI x modelo)"); ax.legend(fontsize=8); ax.grid(alpha=0.25)

    ax = axes[1, 0]
    diff = (g.loc[forest, "our_agbd"] - g.loc[forest, "agbd"]).dropna()
    ax.hist(diff, bins=40, color="#2c5282", alpha=0.85)
    ax.axvline(0, color="k", lw=1)
    ax.set_title("Diferença (modelo - GEDI, classe 3/4)")
    ax.set_xlabel("Mg/ha"); ax.set_ylabel("footprints"); ax.grid(axis="y", alpha=0.25)

    ax = axes[1, 1]; ax.axis("off")
    m = summary["metrics_forest"]
    mi = summary["metrics_intact"]
    md = summary["metrics_degraded_estimated"]
    txt = (
        f"Footprints: {summary['n_footprints']}\n"
        f"GEDI válido: {summary['n_gedi_valid']}\n"
        f"Pareados (mapa+GEDI): {summary['n_with_model_agb']}\n"
        f"Excluídos pelo mapa: {summary['n_model_excluded']}\n\n"
        f"GEDI médio (pareado): {m.get('obs_mean', float('nan')):.1f} Mg/ha\n"
        f"Modelo médio (pareado): {m.get('pred_mean', float('nan')):.1f}\n"
        f"Excluídos, GEDI médio: {summary['gedi_mean_excluded']:.1f}\n"
        f"viés (modelo-GEDI): {m.get('bias', float('nan')):+.1f} Mg/ha\n"
        f"RMSE: {m.get('rmse', float('nan')):.1f}  MAE: {m.get('mae', float('nan')):.1f}\n"
        f"R2: {m.get('r2', float('nan')):.2f}  Spearman: {m.get('spearman', float('nan')):.2f}\n\n"
        f"Intactos: n={summary['n_intact']}  viés {mi.get('bias', float('nan')):+.1f}\n"
        f"Degradados: n={summary['n_degraded_estimated']}  viés {md.get('bias', float('nan')):+.1f}\n\n"
        "Comparação pareada (mesmos footprints)\n(não é validação de campo)"
    )
    ax.text(0.02, 0.98, txt, va="top", fontsize=10, family="monospace")
    ax.set_title("Resumo")
    fig.suptitle("Benchmark do mapa de AGB (PAR, 5 km) contra GEDI L4A", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png = Path(args.out_png); out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=160, facecolor="white")
    plt.close(fig)

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("PNG:", out_png, "| CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
