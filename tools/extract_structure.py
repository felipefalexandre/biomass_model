"""Extrator de metricas estruturais (GEDI L2A/L2B ou CHM LiDAR) em pontos de campo.

- ``--gedi-csv``: tabela de footprints (de ``fetch_gedi_l2``) -> agrega no raio.
- ``--chm``: raster de altura de dossel (ALS/CHM) -> metricas na janela ``half_m``.
Saida: tabela por ponto + resumo (correlacao de Spearman com o alvo, se houver).

Nao usa estrutura como target; serve para avaliacao/estratificacao/challenger (ADR-0022/0027).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.structure import (add_structure_ratios, clean_gedi_l2,
                                     gedi_metrics_at_points, sample_chm_at_points)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--points", required=True, help="CSV com lon/lat e (opcional) alvo")
    ap.add_argument("--gedi-csv", default=None)
    ap.add_argument("--chm", default=None)
    ap.add_argument("--radius-m", type=float, default=50.0)
    ap.add_argument("--half-m", type=float, default=15.0)
    ap.add_argument("--target-col", default="agb_mg_ha")
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    points = pd.read_csv(args.points).reset_index(drop=True)
    frames = [points]
    sources = {}
    if args.gedi_csv:
        g = clean_gedi_l2(pd.read_csv(args.gedi_csv))
        sources["gedi"] = {"path": args.gedi_csv, "n_footprints": int(len(g)),
                           "columns": [c for c in ("cover", "rh98", "rh95", "pai", "fhd_normal")
                                       if c in g.columns]}
        frames.append(add_structure_ratios(
            gedi_metrics_at_points(g, points, radius_m=args.radius_m)))
    if args.chm:
        cm = sample_chm_at_points(args.chm, points["lon"], points["lat"], half_m=args.half_m)
        cm.columns = [f"chm_{c}" for c in cm.columns]
        sources["chm"] = {"path": args.chm, "half_m": args.half_m}
        frames.append(cm)
    if len(frames) == 1:
        raise SystemExit("informe --gedi-csv e/ou --chm")

    out = pd.concat(frames, axis=1)
    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_csv, index=False, encoding="utf-8")

    summary = {"n_points": int(len(points)), "sources": sources, "correlations": {}}
    if args.target_col in out.columns:
        target = pd.to_numeric(out[args.target_col], errors="coerce")
        for col in out.columns:
            if col == args.target_col or not col.startswith(("cover_", "rh", "pai_",
                                                             "fhd_normal_", "chm_")):
                continue
            values = pd.to_numeric(out[col], errors="coerce")
            pair = pd.DataFrame({"y": target, "x": values}).dropna()
            if len(pair) >= 5:
                summary["correlations"][col] = {
                    "n": int(len(pair)),
                    "spearman": float(pair["y"].corr(pair["x"], method="spearman")),
                    "pearson": float(pair["y"].corr(pair["x"])),
                }
    Path(args.out_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                   encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
