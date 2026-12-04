"""Challenger estrutural no PAR: estrutura (GEDI) ajuda a prever AGB degradada?

Compara, com validacao espacial leave-one-block-out nos pontos de campo do PAR:
- mapa (estimativa atual, sem ajuste);
- NDFI (regressao linear);
- estrutura (cover/pai/rh98, GEDI);
- combinado (NDFI + estrutura).

Amostra pequena: resultado exploratorio. Nao usa GEDI como target; so metricas estruturais.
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
from rasterio.enums import Resampling
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from biomass_model.features import sample_raster

STRUCT_COLS = ["cover_mean", "pai_mean", "fhd_normal_mean", "rh98_mean", "rh95_mean",
               "rh90_mean", "rh75_mean", "rh50_mean", "rh25_mean",
               "rh75_ratio", "rh50_ratio", "rh25_ratio",
               "als_cover", "als_gap_fraction", "als_height_p98", "als_height_p50",
               "als_p50_ratio", "als_p75_ratio", "als_point_density"]
#: conjunto compacto e interpretavel (densidade/altura/sub-bosque), ALS antes de GEDI
PREFERRED = ["als_cover", "als_height_p98", "als_p50_ratio", "als_point_density",
             "cover_mean", "pai_mean", "rh98_mean", "rh50_ratio"]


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
            "pearson": float(np.corrcoef(obs, pred)[0, 1]),
            "spearman": float(pd.Series(obs).corr(pd.Series(pred), method="spearman"))}


def _blocks(lon, lat, k):
    from sklearn.cluster import KMeans
    X = np.c_[lon, lat]
    X = (X - X.mean(axis=0)) / X.std(axis=0)
    return KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(X)


def _oof(frame, features, y, blocks, model=None):
    pred = np.full(len(frame), np.nan)
    for b in sorted(set(blocks)):
        te = blocks == b; tr = ~te
        if te.sum() == 0 or tr.sum() < 3:
            continue
        est = model or make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        est.fit(frame.loc[tr, features].to_numpy(float), y[tr])
        pred[te] = est.predict(frame.loc[te, features].to_numpy(float))
    return pred


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--points", required=True)
    ap.add_argument("--structure", action="append", required=True,
                    help="CSV por parcela (pode repetir; merge por observation_id)")
    ap.add_argument("--map", required=True)
    ap.add_argument("--n-blocks", type=int, default=5)
    ap.add_argument("--target-col", default="agb_mg_ha")
    ap.add_argument("--features", default=None,
                    help="lista separada por virgula; default = conjunto compacto PREFERRED")
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-png", required=True)
    args = ap.parse_args()

    pts = pd.read_csv(args.points)
    for path in args.structure:
        s = pd.read_csv(path)
        drop = {"observation_id", args.target_col, "lon", "lat", "site",
                "fitofisionomia_group", "biome"}
        cols = ["observation_id"] + [c for c in s.columns if c not in drop]
        pts = pts.merge(s[cols], on="observation_id", how="left")
    pts["ndfi"] = sample_raster(args.map, pts["lon"].to_numpy(float),
                                pts["lat"].to_numpy(float), indexes=[4],
                                resampling=Resampling.nearest)[:, 0]
    pts["map_estimate"] = sample_raster(args.map, pts["lon"].to_numpy(float),
                                        pts["lat"].to_numpy(float), indexes=[1],
                                        resampling=Resampling.nearest)[:, 0]

    struct_features = [c for c in STRUCT_COLS if c in pts.columns]
    if args.features:
        struct_features = [c.strip() for c in args.features.split(",") if c.strip() in pts.columns]
    else:
        available = [c for c in STRUCT_COLS if c in pts.columns and pts[c].notna().any()]
        struct_features = [c for c in PREFERRED if c in available] or available
    sub = pts.dropna(subset=[args.target_col] + struct_features).reset_index(drop=True)
    if struct_features:
        sub = sub[sub[struct_features].notna().any(axis=1)].reset_index(drop=True)
    y = sub[args.target_col].to_numpy(float)
    blocks = _blocks(sub["lon"].to_numpy(float), sub["lat"].to_numpy(float),
                     min(args.n_blocks, max(2, len(sub) // 3)))

    results = {}
    results["mapa"] = _metrics(y, sub["map_estimate"].to_numpy(float))
    if "ndfi" in sub and sub["ndfi"].notna().any():
        results["ndfi"] = _metrics(y, _oof(sub, ["ndfi"], y, blocks))
    if struct_features:
        results["estrutura"] = _metrics(y, _oof(sub, struct_features, y, blocks))
        if "ndfi" in sub:
            results["combinado"] = _metrics(y, _oof(sub, ["ndfi", *struct_features], y, blocks))

    out = {"n_points": int(len(sub)), "structure_features": struct_features,
           "n_blocks": int(len(set(blocks))), "results": results,
           "caveat": ("amostra pequena; estrutura GEDI e auxiliar (ADR-0027); exploratorio, "
                      "nao validacao")}
    if struct_features:
        from sklearn.linear_model import Ridge
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        final_struct = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(
            sub[struct_features].to_numpy(float), y)
        coefs = final_struct.named_steps["ridge"].coef_
        ranking = sorted(zip(struct_features, coefs), key=lambda x: abs(x[1]), reverse=True)
        out["structure_coefficients"] = [{"feature": f, "coef": float(c)} for f, c in ranking]
        print("ranking estrutura (coef):")
        for f, c in ranking:
            print(f"  {f:28s} {c:+.4f}")
    Path(args.out_json).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    table = pd.DataFrame([{"model": k, **{kk: v.get(kk) for kk in
                                          ("n", "bias", "rmse", "mae", "r2", "pearson", "spearman")}}
                          for k, v in results.items()])
    Path(args.out_csv).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out_csv, index=False, encoding="utf-8")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.bar(table["model"], table["rmse"], color="#2c5282")
    for i, row in table.iterrows():
        ax.text(i, row["rmse"], f"ρ={row['spearman']:.2f}", ha="center", va="bottom",
                fontsize=8)
    ax.set_ylabel("RMSE (Mg/ha)"); ax.set_title(f"Challenger estrutural — PAR (n={len(sub)})")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    Path(args.out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out_png, dpi=160, facecolor="white")
    plt.close(fig)

    print(table.to_string(index=False))
    print("JSON:", args.out_json, "| PNG:", args.out_png)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
