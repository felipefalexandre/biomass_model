"""Sensibilidade da retencao de AGB degradada a r_min e alpha.

Recomputa a AGB final a partir das bandas do mapa (potencial intacto, NDFI, estado,
classe) para uma grade de parametros e avalia contra GEDI L4A e EBA (benchmarks, nao
campo). Nao reexecuta o mapa; usa as mesmas formulas de `degradation.py`.

Uso:
  python tools/degradation_sensitivity.py \
    --map data/processed/validation_base/par2018_agb_5km_30m_degrad.tif \
    --eba-grid data/processed/benchmark/eba_on_mapgrid_30m_degrad.tif \
    --gedi data/processed/benchmark/gedi_par_5km.csv \
    --out-csv data/reference/benchmark/sensibilidade_retencao.csv \
    --out-json data/reference/benchmark/sensibilidade_retencao.json \
    --out-png docs/figuras/sensibilidade_retencao.png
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
from rasterio.enums import Resampling

from biomass_model.degradation import degradation_severity, retention_ratio
from biomass_model.features import sample_raster

THRESHOLD = 0.55


def _metrics(obs, pred):
    obs = np.asarray(obs, float); pred = np.asarray(pred, float)
    m = np.isfinite(obs) & np.isfinite(pred)
    obs, pred = obs[m], pred[m]
    if len(obs) < 3:
        return {"n": int(len(obs))}
    r = pred - obs
    ss = np.sum((obs - obs.mean()) ** 2)
    return {
        "n": int(len(obs)), "obs_mean": float(obs.mean()), "pred_mean": float(pred.mean()),
        "bias": float(r.mean()), "rmse": float(np.sqrt((r ** 2).mean())),
        "mae": float(np.abs(r).mean()),
        "r2": float(1 - np.sum(r ** 2) / ss) if ss > 0 else float("nan"),
        "pearson": float(np.corrcoef(obs, pred)[0, 1]),
        "spearman": float(pd.Series(obs).corr(pd.Series(pred), method="spearman")),
    }


def _apply(intact, ndfi, state, cls, r_min, alpha):
    sev = degradation_severity(ndfi, THRESHOLD, 0.0)
    ret = retention_ratio(sev, state, None, {"r_min": r_min, "alpha": alpha})
    degraded = (state == 2) & np.isin(cls, [3])
    out = np.asarray(intact, float).copy()
    out[degraded] = intact[degraded] * ret[degraded]
    out[(state == 4) | (state == 0)] = np.nan
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--map", required=True)
    ap.add_argument("--eba-grid", required=True)
    ap.add_argument("--gedi", required=True)
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-png", required=True)
    args = ap.parse_args()

    with rasterio.open(args.map) as ds:
        agbd = ds.read(1, masked=True).filled(np.nan)
        ndfi = ds.read(4, masked=True).filled(np.nan)
        cls = ds.read(6, masked=True).filled(np.nan)
        intact = ds.read(8, masked=True).filled(np.nan)
        state = ds.read(10, masked=True).filled(np.nan)
    with rasterio.open(args.eba_grid) as ds:
        eba = ds.read(1, masked=True).filled(np.nan)

    g = pd.read_csv(args.gedi)
    lon = g["lon_lowestmode"].to_numpy(float)
    lat = g["lat_lowestmode"].to_numpy(float)
    vals = sample_raster(args.map, lon, lat, indexes=[1, 4, 6, 8, 10],
                         resampling=Resampling.nearest)
    g_intact, g_ndfi, g_cls, g_state = vals[:, 3], vals[:, 1], vals[:, 2], vals[:, 4]
    gedi_obs = g["agbd"].to_numpy(float)
    gedi_ok = np.isfinite(gedi_obs) & (gedi_obs >= 0) & np.isfinite(g_intact)

    forest = np.isfinite(intact) & np.isfinite(eba) & np.isin(cls, [3, 4])
    eba_obs = eba[forest]

    rows = []
    grid = [(r, a) for r in (0.05, 0.10, 0.20) for a in (0.5, 1.0, 2.0)]
    for r_min, alpha in grid:
        est_pix = _apply(intact, ndfi, state, cls, r_min, alpha)
        deg_mask = (state == 2) & np.isin(cls, [3]) & np.isfinite(est_pix)
        # EBA (pixels pareados)
        m_eba = _metrics(eba[forest], est_pix[forest])
        m_eba_deg = _metrics(eba[deg_mask], est_pix[deg_mask])
        # GEDI (footprints pareados)
        est_g = _apply(g_intact, g_ndfi, g_state, g_cls, r_min, alpha)
        m_gedi = _metrics(gedi_obs[gedi_ok], est_g[gedi_ok])
        g_deg = gedi_ok & (g_state == 2) & np.isin(g_cls, [3])
        m_gedi_deg = _metrics(gedi_obs[g_deg], est_g[g_deg])
        rows.append({
            "r_min": r_min, "alpha": alpha,
            "eba_n": m_eba.get("n"), "eba_bias": m_eba.get("bias"),
            "eba_rmse": m_eba.get("rmse"), "eba_r": m_eba.get("pearson"),
            "eba_degraded_n": m_eba_deg.get("n"), "eba_degraded_bias": m_eba_deg.get("bias"),
            "gedi_n": m_gedi.get("n"), "gedi_bias": m_gedi.get("bias"),
            "gedi_rmse": m_gedi.get("rmse"), "gedi_r": m_gedi.get("pearson"),
            "gedi_degraded_n": m_gedi_deg.get("n"), "gedi_degraded_bias": m_gedi_deg.get("bias"),
        })
    table = pd.DataFrame(rows)
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_csv, index=False, encoding="utf-8")
    Path(args.out_json).write_text(
        json.dumps({"threshold": THRESHOLD, "rows": rows,
                    "note": "benchmarks; nao validacao de campo"}, indent=2,
                   ensure_ascii=False), encoding="utf-8")

    base = table[(table["r_min"] == 0.10) & (table["alpha"] == 1.0)].iloc[0]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for ax, col, title in ((axes[0], "eba_degraded_bias", "EBA — degradados (viés)"),
                           (axes[1], "gedi_degraded_bias", "GEDI — degradados (viés)")):
        for alpha in (0.5, 1.0, 2.0):
            sub = table[table["alpha"] == alpha].sort_values("r_min")
            ax.plot(sub["r_min"], sub[col], marker="o", label=f"alpha={alpha}")
        ax.axhline(0, color="k", lw=1)
        ax.set_title(title); ax.set_xlabel("r_min"); ax.set_ylabel("viés (Mg/ha)")
        ax.grid(alpha=0.25); ax.legend(fontsize=8)
    fig.suptitle("Sensibilidade da retenção (mapa 30 m, PAR 2018)")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    Path(args.out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out_png, dpi=160, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    print("default (r_min=0.10, alpha=1.0):",
          f"EBA degradado viés {base['eba_degraded_bias']:+.1f};",
          f"GEDI degradado viés {base['gedi_degraded_bias']:+.1f}")
    print("CSV:", out_csv, "| PNG:", args.out_png)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
