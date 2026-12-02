"""Relatorio visual da recalibracao com clima (base vs amazon_clim) em FN/PAR.

Gera PNG (dispersao observado x previsto e barras de vies/RMSE) e CSV de metricas.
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


def _metrics(o, p):
    o = np.asarray(o, float); p = np.asarray(p, float)
    r = p - o
    ss = np.sum((o - o.mean()) ** 2)
    return {"n": int(len(o)), "bias": float(r.mean()),
            "rmse": float(np.sqrt((r ** 2).mean())),
            "mae": float(np.abs(r).mean()),
            "r2": float(1 - np.sum(r ** 2) / ss) if ss > 0 else np.nan}


def _load(pred_csv, feat_csv):
    feat = pd.read_csv(feat_csv)[["observation_id", "mapbiomas_class"]]
    d = pd.read_csv(pred_csv).merge(feat, on="observation_id")
    return d[d["mapbiomas_class"] == 3]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fn-base", required=True)
    ap.add_argument("--fn-clim", required=True)
    ap.add_argument("--par-base", required=True)
    ap.add_argument("--par-clim", required=True)
    ap.add_argument("--fn-feat", required=True)
    ap.add_argument("--par-feat", required=True)
    ap.add_argument("--base-metrics", required=True)
    ap.add_argument("--clim-metrics", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    args = ap.parse_args()

    data = {
        "FN_base": _load(args.fn_base, args.fn_feat),
        "FN_clim": _load(args.fn_clim, args.fn_feat),
        "PAR_base": _load(args.par_base, args.par_feat),
        "PAR_clim": _load(args.par_clim, args.par_feat),
    }
    rows = []
    for key, d in data.items():
        m = _metrics(d["observed"], d["pred"])
        m["model"] = key
        rows.append(m)
    for tag, path in (("base", args.base_metrics), ("clim", args.clim_metrics)):
        js = json.loads(Path(path).read_text(encoding="utf-8"))
        overall = js.get("overall", js)
        rows.append({"model": f"{tag}_cv", "n": overall.get("n"),
                     "bias": overall.get("bias"), "rmse": overall.get("rmse"),
                     "mae": overall.get("mae"), "r2": overall.get("r2")})
    table = pd.DataFrame(rows)
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_csv, index=False, encoding="utf-8")

    fig, axes = plt.subplots(2, 2, figsize=(11, 9))
    for ax, (site, base_key, clim_key) in zip(
        (axes[0, 0], axes[0, 1]),
        (("FN", "FN_base", "FN_clim"), ("PAR", "PAR_base", "PAR_clim")),
    ):
        b = data[base_key]; c = data[clim_key]
        ax.scatter(b["observed"], b["pred"], s=28, alpha=0.75, label="base", color="#2b6cb0")
        ax.scatter(c["observed"], c["pred"], s=28, alpha=0.75, label="clim", color="#c05621")
        lim = [0, max(b["observed"].max(), b["pred"].max(), c["pred"].max()) * 1.05]
        ax.plot(lim, lim, "k--", lw=1)
        ax.set_xlim(lim); ax.set_ylim(lim)
        ax.set_xlabel("AGBD observada (Mg/ha)"); ax.set_ylabel("AGBD prevista (Mg/ha)")
        ax.set_title(f"{site} (dominio classe 3)"); ax.legend(); ax.grid(alpha=0.25)

    ax = axes[1, 0]
    labels = ["FN", "PAR"]
    base_bias = [table.loc[table.model == "FN_base", "bias"].iloc[0],
                 table.loc[table.model == "PAR_base", "bias"].iloc[0]]
    clim_bias = [table.loc[table.model == "FN_clim", "bias"].iloc[0],
                 table.loc[table.model == "PAR_clim", "bias"].iloc[0]]
    x = np.arange(len(labels)); w = 0.35
    ax.bar(x - w/2, base_bias, w, label="base", color="#2b6cb0")
    ax.bar(x + w/2, clim_bias, w, label="clim", color="#c05621")
    ax.set_xticks(x); ax.set_xticklabels(labels); ax.axhline(0, color="k", lw=0.8)
    ax.set_title("Vies externo (Mg/ha)"); ax.legend(); ax.grid(axis="y", alpha=0.25)

    ax = axes[1, 1]
    base_rmse = [table.loc[table.model == "FN_base", "rmse"].iloc[0],
                 table.loc[table.model == "PAR_base", "rmse"].iloc[0]]
    clim_rmse = [table.loc[table.model == "FN_clim", "rmse"].iloc[0],
                 table.loc[table.model == "PAR_clim", "rmse"].iloc[0]]
    ax.bar(x - w/2, base_rmse, w, label="base", color="#2b6cb0")
    ax.bar(x + w/2, clim_rmse, w, label="clim", color="#c05621")
    ax.set_xticks(x); ax.set_xticklabels(labels)
    ax.set_title("RMSE externo (Mg/ha)"); ax.legend(); ax.grid(axis="y", alpha=0.25)

    fig.suptitle("Recalibracao com clima (MERGE/CPTEC): base vs amazon_clim", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png = Path(args.out_png); out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=170, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    print("PNG:", out_png, "| CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
