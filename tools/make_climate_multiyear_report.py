"""Resumo visual base x clima anual x clima multi-ano (Amazon/Cerrado + externo FN/PAR)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def _cv(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    o = d.get("overall", d)
    return {"n": o.get("n"), "bias": o.get("bias"), "rmse": o.get("rmse"),
            "mae": o.get("mae"), "r2": o.get("r2")}


def _ext(pred_csv, feat_csv):
    feat = pd.read_csv(feat_csv)[["observation_id", "mapbiomas_class"]]
    d = pd.read_csv(pred_csv).merge(feat, on="observation_id")
    d = d[d["mapbiomas_class"] == 3]
    o = d["observed"].to_numpy(float); p = d["pred"].to_numpy(float); r = p - o
    ss = np.sum((o - o.mean()) ** 2)
    return {"n": len(d), "bias": float(r.mean()),
            "rmse": float(np.sqrt((r ** 2).mean())),
            "mae": float(np.abs(r).mean()),
            "r2": float(1 - np.sum(r ** 2) / ss) if ss > 0 else np.nan}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("amazon-base", "amazon-clim", "amazon-multiclim",
              "cerrado-base", "cerrado-clim", "cerrado-multiclim"):
        ap.add_argument(f"--{k}", required=True)
    for k in ("fn-base", "fn-clim", "fn-multiclim", "par-base", "par-clim", "par-multiclim",
              "fn-feat", "par-feat"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    a = ap.parse_args()

    rows = []
    for biome, base, clim, mc in (
        ("Amazon", a.amazon_base, a.amazon_clim, a.amazon_multiclim),
        ("Cerrado", a.cerrado_base, a.cerrado_clim, a.cerrado_multiclim),
    ):
        for tag, path in (("base", base), ("clim", clim), ("multiclim", mc)):
            m = _cv(path); m["dataset"] = f"{biome}_{tag}_cv"; rows.append(m)
    for site, base, clim, mc in (
        ("FN", a.fn_base, a.fn_clim, a.fn_multiclim),
        ("PAR", a.par_base, a.par_clim, a.par_multiclim),
    ):
        feat = a.fn_feat if site == "FN" else a.par_feat
        for tag, path in (("base", base), ("clim", clim), ("multiclim", mc)):
            m = _ext(path, feat); m["dataset"] = f"{site}_{tag}"; rows.append(m)
    table = pd.DataFrame(rows)[["dataset", "n", "bias", "rmse", "mae", "r2"]]
    Path(a.out_csv).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(a.out_csv, index=False, encoding="utf-8")

    def v(ds, col):
        return float(table.loc[table.dataset == ds, col].iloc[0])

    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
    x = np.arange(2); w = 0.26
    variants = [("base", "#2b6cb0"), ("clim", "#c05621"), ("multiclim", "#2f855a")]

    def grouped(ax, groups, col, title, ref_zero=False, suffix=""):
        for j, (tag, color) in enumerate(variants):
            vals = [v(f"{g}_{tag}{suffix}", col) for g in groups]
            ax.bar(x + (j - 1) * w, vals, w, label=tag, color=color)
        ax.set_xticks(x); ax.set_xticklabels(groups)
        if ref_zero:
            ax.axhline(0, color="k", lw=0.8)
        ax.set_title(title); ax.legend(); ax.grid(axis="y", alpha=0.25)

    grouped(axes[0, 0], ["Amazon", "Cerrado"], "r2", "CV espacial - R2", True, "_cv")
    grouped(axes[0, 1], ["Amazon", "Cerrado"], "rmse", "CV espacial - RMSE (Mg/ha)", False, "_cv")
    grouped(axes[1, 0], ["FN", "PAR"], "bias", "Externo (Amazon) - vies (Mg/ha)", True)
    grouped(axes[1, 1], ["FN", "PAR"], "rmse", "Externo (Amazon) - RMSE (Mg/ha)")
    fig.suptitle("Clima: base x anual x multi-ano (MERGE/CPTEC)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    Path(a.out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out_png, dpi=170, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    print("PNG:", a.out_png, "| CSV:", a.out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
