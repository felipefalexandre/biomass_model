"""Resumo visual da recalibracao com clima: Amazon e Cerrado.

Le os metrics.json (CV) e o recalibracao_clima.csv (externo FN/PAR) e gera PNG + CSV.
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


def _cv(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    o = d.get("overall", d)
    return {"n": o.get("n"), "r2": o.get("r2"), "rmse": o.get("rmse"),
            "mae": o.get("mae"), "bias": o.get("bias")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--amazon-base", required=True)
    ap.add_argument("--amazon-clim", required=True)
    ap.add_argument("--cerrado-base", required=True)
    ap.add_argument("--cerrado-clim", required=True)
    ap.add_argument("--external-csv", required=True)
    ap.add_argument("--out-png", required=True)
    ap.add_argument("--out-csv", required=True)
    args = ap.parse_args()

    rows = []
    for biome, base, clim in (
        ("Amazon", args.amazon_base, args.amazon_clim),
        ("Cerrado", args.cerrado_base, args.cerrado_clim),
    ):
        for tag, path in (("base", base), ("clim", clim)):
            m = _cv(path); m["dataset"] = f"{biome}_{tag}_cv"
            rows.append(m)
    ext = pd.read_csv(args.external_csv)
    for _, r in ext.iterrows():
        if str(r["model"]) in {"FN_base", "FN_clim", "PAR_base", "PAR_clim"}:
            rows.append({"dataset": r["model"], "n": r["n"], "bias": r["bias"],
                         "rmse": r["rmse"], "mae": r["mae"], "r2": r["r2"]})
    table = pd.DataFrame(rows)[["dataset", "n", "bias", "rmse", "mae", "r2"]]
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_csv, index=False, encoding="utf-8")

    def val(ds, col):
        return float(table.loc[table.dataset == ds, col].iloc[0])

    fig, axes = plt.subplots(2, 2, figsize=(11, 8.5))
    w = 0.35
    # CV R2
    ax = axes[0, 0]
    x = np.arange(2)
    ax.bar(x - w/2, [val("Amazon_base_cv", "r2"), val("Cerrado_base_cv", "r2")], w,
           label="base", color="#2b6cb0")
    ax.bar(x + w/2, [val("Amazon_clim_cv", "r2"), val("Cerrado_clim_cv", "r2")], w,
           label="clim", color="#c05621")
    ax.set_xticks(x); ax.set_xticklabels(["Amazon", "Cerrado"]); ax.axhline(0, color="k", lw=0.8)
    ax.set_title("CV espacial - R2"); ax.legend(); ax.grid(axis="y", alpha=0.25)
    # CV RMSE
    ax = axes[0, 1]
    ax.bar(x - w/2, [val("Amazon_base_cv", "rmse"), val("Cerrado_base_cv", "rmse")], w,
           label="base", color="#2b6cb0")
    ax.bar(x + w/2, [val("Amazon_clim_cv", "rmse"), val("Cerrado_clim_cv", "rmse")], w,
           label="clim", color="#c05621")
    ax.set_xticks(x); ax.set_xticklabels(["Amazon", "Cerrado"])
    ax.set_title("CV espacial - RMSE (Mg/ha)"); ax.legend(); ax.grid(axis="y", alpha=0.25)
    # External bias
    ax = axes[1, 0]
    ax.bar(x - w/2, [val("FN_base", "bias"), val("PAR_base", "bias")], w,
           label="base", color="#2b6cb0")
    ax.bar(x + w/2, [val("FN_clim", "bias"), val("PAR_clim", "bias")], w,
           label="clim", color="#c05621")
    ax.set_xticks(x); ax.set_xticklabels(["FN", "PAR"]); ax.axhline(0, color="k", lw=0.8)
    ax.set_title("Externo (Amazon) - vies (Mg/ha)"); ax.legend(); ax.grid(axis="y", alpha=0.25)
    # External RMSE
    ax = axes[1, 1]
    ax.bar(x - w/2, [val("FN_base", "rmse"), val("PAR_base", "rmse")], w,
           label="base", color="#2b6cb0")
    ax.bar(x + w/2, [val("FN_clim", "rmse"), val("PAR_clim", "rmse")], w,
           label="clim", color="#c05621")
    ax.set_xticks(x); ax.set_xticklabels(["FN", "PAR"])
    ax.set_title("Externo (Amazon) - RMSE (Mg/ha)"); ax.legend(); ax.grid(axis="y", alpha=0.25)

    fig.suptitle("Recalibracao com clima (MERGE/CPTEC): base vs clim", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png = Path(args.out_png); out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=170, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    print("PNG:", out_png, "| CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
