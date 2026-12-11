"""Reconstroi `maraca_cells.csv` a partir dos dados brutos de Maraca.

A regra de agregacao (antes so documentada em `_maraca`) fica explicita e
reproduzivel: celula de 0,01 grau por `floor`, AGBD por parcela = Mg/500 m2
x 20, descarte de parcelas > `--max-agbd` e minimo de `--min-plots` parcelas
por celula (0,25 ha). O split e por trilha (default: L5/L6 = validacao).

Uso:
  python tools/build_maraca_cells.py \
    --location data/raw/inventarios/maraca/biomass/<dataset>/location_plot.xlsx \
    --biomass data/raw/inventarios/maraca/biomass/<dataset>/biomass_carbon.xlsx \
    --out data/processed/validation_base/maraca_cells.csv

Com `--check`, compara com o CSV existente e falha se divergir.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from biomass_model.validation_base import maraca_cell_table


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--location", required=True)
    ap.add_argument("--biomass", required=True)
    ap.add_argument(
        "--out", default="data/processed/validation_base/maraca_cells.csv")
    ap.add_argument("--min-plots", type=int, default=5)
    ap.add_argument("--max-agbd", type=float, default=500.0)
    ap.add_argument(
        "--validation-trails", default="L5,L6",
        help="trilhas usadas como validacao (separadas por virgula)")
    ap.add_argument(
        "--check", action="store_true",
        help="nao escreve; compara com --out e falha se divergir")
    args = ap.parse_args()

    trails = tuple(t.strip() for t in args.validation_trails.split(",") if t.strip())
    table = maraca_cell_table(
        args.location, args.biomass, min_plots=args.min_plots,
        max_agbd=args.max_agbd, validation_trails=trails,
    )
    columns = ["cell_id", "n", "agb", "trails", "lon", "lat", "site", "split"]
    table = table[columns]
    out = Path(args.out)

    summary = {
        "cells": int(len(table)),
        "plots_used": int(table["n"].sum()),
        "agb_mean": float(table["agb"].mean()),
        "split": table["split"].value_counts().to_dict(),
        "validation_trails": list(trails),
        "min_plots": args.min_plots,
        "max_agbd": args.max_agbd,
        "out": str(out),
    }

    if args.check:
        old = pd.read_csv(out)
        same_ids = old["cell_id"].astype(str).tolist() == table["cell_id"].astype(str).tolist()
        same_values = same_ids and len(old) == len(table) and all(
            (old["n"].to_numpy() == table["n"].to_numpy())
        ) and bool(
            (old["agb"].astype(float) - table["agb"].astype(float)).abs().max() < 1e-9
        ) and old["trails"].astype(str).tolist() == table["trails"].astype(str).tolist()
        same_split = same_ids and old["split"].astype(str).tolist() == \
            table["split"].astype(str).tolist()
        summary["check"] = {
            "ok": bool(same_values and same_split),
            "same_ids": same_ids,
            "same_values": bool(same_values),
            "same_split": bool(same_split),
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0 if summary["check"]["ok"] else 1

    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False, encoding="utf-8")
    summary["sha256"] = _sha256(out)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
