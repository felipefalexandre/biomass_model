"""Compara as features antigas (rasters por sitio) com as re-extraidas (composto anual).

Le `features_ready_30m.csv` (antigo) e `features_ready_annual.csv` (novo), junta por `site` e
reporta: n comum, delta por feature, correlacao de Spearman com AGB (antigo vs novo).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def _corr(frame: pd.DataFrame, col: str, target: str) -> float:
    if col not in frame.columns or target not in frame.columns:
        return float("nan")
    pair = frame[[target, col]].dropna()
    return float(pair[target].corr(pair[col], method="spearman")) if len(pair) >= 5 else float("nan")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--old", default="data/processed/features/features_ready_30m.csv")
    ap.add_argument("--new", default="data/processed/feature_store/rebuild/features_ready_annual.csv")
    ap.add_argument("--target", default="agb_mg_ha")
    ap.add_argument("--out-json", default="data/reference/audit/reextract_compare.json")
    args = ap.parse_args()

    old = pd.read_csv(args.old)
    new = pd.read_csv(args.new)
    merged = old.merge(new, on="site", suffixes=("_old", "_new"))
    base = [c for c in old.columns
            if c.startswith(("s2_", "mb_")) or c in ("elev", "slope", "aspect")]
    rows = []
    for col in base:
        o, n = col + "_old", col + "_new"
        if o not in merged.columns or n not in merged.columns:
            continue
        delta = (merged[n] - merged[o]).dropna()
        rel = (delta.abs() / merged[o].abs().replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).median()
        rows.append({"feature": col, "n": int(delta.size),
                     "mean_delta": float(delta.mean()),
                     "mean_abs_delta": float(delta.abs().mean()),
                     "median_rel_abs": float(rel) if np.isfinite(rel) else None})
    corr = {}
    for col in ("s2_ndvi", "s2_evi", "s2_swir16", "s2_ndvi_p10", "s2_ndvi_p90",
                "s2_ndvi_amp", "elev"):
        corr[col + "_old"] = _corr(merged, col + "_old", args.target + "_old")
        new_col = col + "_new" if col + "_new" in merged.columns else col
        corr[col + "_new"] = _corr(merged, new_col, args.target + "_old")
    out = {
        "n_old": int(len(old)), "n_new": int(len(new)), "n_common_sites": int(len(merged)),
        "new_feature_columns": [c for c in new.columns if c.startswith(("s2_", "als_", "veg_", "clim_"))],
        "feature_deltas": rows,
        "spearman_with_agb": corr,
        "note": ("novo = composto anual (16 bandas/percentis); antigo = raster por sitio "
                 "(10 bandas). Deltas refletem o suporte/estatistica diferente."),
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    table = pd.DataFrame(rows)
    print(table.to_string(index=False))
    print(json.dumps({"n_common": out["n_common_sites"],
                      "spearman_with_agb": corr}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
