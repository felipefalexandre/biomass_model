"""Calibracao local no PAR 2018 com as 40 parcelas de campo (split espacial).

Problema: o modelo campo-first (floresta cheia) superestima a paisagem degradada do PAR
(~193 vs ~78 Mg/ha observado). ADR-0017 exige calibracao local por regiao.

Desenho honesto (sem contaminar a validacao):
- 37 parcelas com valor no mapa; blocos espaciais (KMeans) = 5;
- leave-one-block-out: calibra nos outros blocos, avalia no bloco retido (OOF);
- metodos: aditivo, razao, linear e kriging por distancia inversa (IDW) de residuos;
- reporta vies/RMSE/MAE/R2/Pearson antes e depois;
- aplica o ajuste global (todas as parcelas) ao mapa e mede GEDI/EBA como sensibilidade.

Cautela: as 40 parcelas sao a validacao externa do PAR; ao usa-las para calibrar (mesmo com
split espacial), elas deixam de ser totalmente independentes. O OOF por bloco e a metrica honesta.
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

from biomass_model.features import sample_raster


def _metrics(obs, pred):
    obs = np.asarray(obs, float); pred = np.asarray(pred, float)
    m = np.isfinite(obs) & np.isfinite(pred)
    obs, pred = obs[m], pred[m]
    if len(obs) < 3:
        return {"n": int(len(obs))}
    r = pred - obs
    ss = np.sum((obs - obs.mean()) ** 2)
    return {"n": int(len(obs)), "obs_mean": float(obs.mean()), "pred_mean": float(pred.mean()),
            "bias": float(r.mean()), "rmse": float(np.sqrt((r ** 2).mean())),
            "mae": float(np.abs(r).mean()),
            "r2": float(1 - np.sum(r ** 2) / ss) if ss > 0 else float("nan"),
            "pearson": float(np.corrcoef(obs, pred)[0, 1])}


def _blocks(lon, lat, k):
    from sklearn.cluster import KMeans
    X = np.c_[lon, lat]
    X = (X - X.mean(axis=0)) / X.std(axis=0)
    km = KMeans(n_clusters=k, random_state=42, n_init=10).fit(X)
    return km.labels_


def _idw_residual(lon_tr, lat_tr, res_tr, lon_te, lat_te, power=2):
    out = np.empty(len(lon_te))
    for i, (x, y) in enumerate(zip(lon_te, lat_te)):
        dx = (lon_tr - x) * 111_320.0 * np.cos(np.deg2rad(y))
        dy = (lat_tr - y) * 111_320.0
        d = np.hypot(dx, dy)
        w = 1.0 / (d ** power + 1e-6)
        out[i] = float(np.sum(w * res_tr) / np.sum(w))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--obs", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--eba-grid", default=None)
    ap.add_argument("--gedi", default=None)
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--n-blocks", type=int, default=5)
    args = ap.parse_args()

    obs = pd.read_csv(args.obs)
    v = sample_raster(args.map, obs["lon"].to_numpy(float), obs["lat"].to_numpy(float),
                      indexes=[1, 4, 6, 8, 10], resampling=Resampling.nearest)
    obs["pred_raw"] = v[:, 0]       # estimativa final do mapa (com degradacao)
    obs["ndfi"] = v[:, 1]
    obs["cls"] = v[:, 2]
    obs["pred_intact"] = v[:, 3]
    obs["state"] = v[:, 4]
    d = obs[np.isfinite(obs["pred_raw"]) & np.isfinite(obs["agb_mg_ha"])].reset_index(drop=True)
    d = d[np.isin(d["cls"], [3, 4])].reset_index(drop=True)

    lon = d["lon"].to_numpy(float); lat = d["lat"].to_numpy(float)
    obs_y = d["agb_mg_ha"].to_numpy(float); pred = d["pred_raw"].to_numpy(float)
    d["block"] = _blocks(lon, lat, min(args.n_blocks, len(d)))

    methods = ["additive", "ratio", "linear", "idw"]
    oof = {m: np.full(len(d), np.nan) for m in methods}
    for b in sorted(d["block"].unique()):
        te = (d["block"] == b).to_numpy(); tr = ~te
        if tr.sum() < 3 or te.sum() == 0:
            continue
        o, p = obs_y[tr], pred[tr]
        delta = float(np.mean(o - p)); ratio = float(np.mean(o) / np.mean(p))
        oof["additive"][te] = pred[te] + delta
        oof["ratio"][te] = pred[te] * ratio
        if np.std(p) > 1e-6:
            slope, intercept = np.polyfit(p, o, 1)
            oof["linear"][te] = intercept + slope * pred[te]
        else:
            oof["linear"][te] = pred[te] + delta
        resid = p - o
        oof["idw"][te] = pred[te] - _idw_residual(lon[tr], lat[tr], resid, lon[te], lat[te])

    results = {"n": int(len(d)), "n_blocks": int(d["block"].nunique()),
               "raw": _metrics(obs_y, pred)}
    for m in methods:
        results[m] = _metrics(obs_y, oof[m])

    # ajuste global (todas as parcelas) -> sensibilidade no mapa
    delta = float(np.mean(obs_y - pred)); ratio = float(np.mean(obs_y) / np.mean(pred))
    if np.std(pred) > 1e-6:
        slope, intercept = np.polyfit(pred, obs_y, 1)
    else:
        slope, intercept = 0.0, float(np.mean(obs_y))
    global_fit = {"additive_delta": delta, "ratio": ratio,
                  "linear_intercept": float(intercept), "linear_slope": float(slope)}

    map_effect = {}
    if args.gedi or args.eba_grid:
        with rasterio.open(args.map) as ds:
            agbd = ds.read(1, masked=True).filled(np.nan)
            cls = ds.read(6, masked=True).filled(np.nan)
            state = ds.read(10, masked=True).filled(np.nan)
        for name, cal in (
            ("raw", agbd),
            ("additive", np.clip(agbd + delta, 0, 600)),
            ("ratio", np.clip(agbd * ratio, 0, 600)),
            ("linear", np.clip(intercept + slope * agbd, 0, 600)),
        ):
            m = {}
            if args.gedi:
                g = pd.read_csv(args.gedi)
                glon = g["lon_lowestmode"].to_numpy(float)
                glat = g["lat_lowestmode"].to_numpy(float)
                gv = sample_raster(args.map, glon, glat, indexes=[1], resampling=Resampling.nearest)[:, 0]
                gcls = sample_raster(args.map, glon, glat, indexes=[6], resampling=Resampling.nearest)[:, 0]
                ok = np.isfinite(g["agbd"].to_numpy(float)) & (g["agbd"] >= 0) & np.isfinite(gv)
                pv = {"raw": gv, "additive": gv + delta, "ratio": gv * ratio,
                      "linear": intercept + slope * gv}[name]
                m["gedi"] = _metrics(g["agbd"].to_numpy(float)[ok], pv[ok])
            if args.eba_grid:
                with rasterio.open(args.eba_grid) as ds:
                    eba = ds.read(1, masked=True).filled(np.nan)
                forest = np.isfinite(cal) & np.isfinite(eba) & np.isin(cls, [3, 4])
                m["eba"] = _metrics(eba[forest], cal[forest])
            map_effect[name] = m

    out = {"obs": args.obs, "map": args.map, "global_fit": global_fit,
           "oof": results, "map_effect": map_effect,
           "caveat": ("parcelas PAR sao a validacao externa; OOF por bloco e a metrica honesta; "
                      "aplicar ao mapa e sensibilidade regional"),
           "note": "calibracao local com campo (ADR-0017); nao e validacao independente"}
    Path(args.out_json).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    table = pd.DataFrame([{"method": m, **{k: results[m].get(k) for k in
                                           ("n", "obs_mean", "pred_mean", "bias", "rmse", "mae", "r2", "pearson")}}
                          for m in ["raw", *methods]])
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_csv, index=False, encoding="utf-8")

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    ax = axes[0]
    ax.scatter(obs_y, pred, s=30, color="#718096", label="bruto")
    ax.scatter(obs_y, oof["idw"], s=30, color="#dd6b20", label="IDW (OOF)")
    lim = [0, max(220, float(np.nanmax(obs_y)))]
    ax.plot(lim, lim, "k--", lw=1); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("AGB observada (Mg/ha)"); ax.set_ylabel("AGB calibrada (Mg/ha)")
    ax.set_title("Calibração local (OOF por bloco)"); ax.legend(fontsize=8); ax.grid(alpha=0.25)
    ax = axes[1]
    x = np.arange(len(table)); w = 0.4
    ax.bar(x - w / 2, table["bias"], w, label="viés", color="#2c5282")
    ax.bar(x + w / 2, table["rmse"], w, label="RMSE", color="#c53030", alpha=0.8)
    ax.set_xticks(x); ax.set_xticklabels(table["method"], rotation=20)
    ax.axhline(0, color="k", lw=1); ax.set_ylabel("Mg/ha")
    ax.set_title("Bruto vs calibrado"); ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.25)
    fig.suptitle("Calibração local — PAR 2018 (37 parcelas, 5 blocos)")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    Path(args.out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out_png, dpi=160, facecolor="white")
    plt.close(fig)

    print(table.to_string(index=False))
    print("global_fit", json.dumps(global_fit, ensure_ascii=False))
    for name, eff in map_effect.items():
        print(name, {k: {kk: round(vv, 1) for kk, vv in v.items() if kk in ("bias", "rmse", "pearson")}
                     for k, v in eff.items()})
    print("JSON:", args.out_json, "| PNG:", args.out_png)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
