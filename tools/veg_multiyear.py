"""Features multi-ano de indices de vegetacao (S2 anual) em pontos de campo.

Le uma lista/glob de compostos anuais (`s2_annual_*.tif`), amostra os indices em cada ponto
e calcula estatisticas temporais (media, tendencia, min/max, mudanca).

Uso:
  python tools/veg_multiyear.py \
    --composites "data/processed/validation_base/s2_annual_par*.tif" \
    --points data/processed/validation_base/par_2018_obs.csv \
    --out-csv data/reference/structure/par2018_veg_multiyear.csv \
    --out-json data/reference/structure/par2018_veg_multiyear.json
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import pandas as pd

from biomass_model.vegetation import (annual_index_table, temporal_summary,
                                      year_from_path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--composites", required=True,
                    help="glob ou lista separada por virgula de compostos anuais")
    ap.add_argument("--points", required=True)
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--target-col", default="agb_mg_ha")
    args = ap.parse_args()

    paths: list[str] = []
    for item in args.composites.split(","):
        item = item.strip()
        if not item:
            continue
        if any(ch in item for ch in "*?["):
            paths.extend(sorted(glob.glob(item)))
        else:
            paths.append(item)
    composites = {year_from_path(p): p for p in paths}
    if not composites:
        raise SystemExit("nenhum composto encontrado")

    pts = pd.read_csv(args.points).reset_index(drop=True)
    annual = annual_index_table(composites, pts["lon"], pts["lat"])
    years = sorted(composites)
    summ = temporal_summary(annual, years)

    meta_cols = [c for c in ("observation_id", "lon", "lat", args.target_col)
                 if c in pts.columns]
    out = pd.concat([pts[meta_cols], annual, summ], axis=1)
    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_csv, index=False, encoding="utf-8")

    summary = {"n_points": int(len(pts)), "years": years,
               "n_temporal_features": int(summ.shape[1]),
               "composites": {str(y): str(p) for y, p in composites.items()}}
    Path(args.out_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                   encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
