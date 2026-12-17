"""Passo 17 — teste pareado R-12/D-T26 (fitofisionomia_group como preditor).

Executa baseline vs baseline + one-hot de fitofisionomia_group em
ready_r04_v3.csv sob o protocolo de R-08/benchmark (folds espaciais + LOSO,
seed 42, RF 60 arvores). Diagnostico apenas: sem retreino, sem registry, sem
champion. Grava o relatorio em data/reference/validation/fitofisionomia_paired_v1.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from biomass_model.fitofisionomia_paired import run_fitofisionomia_paired


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--csv", default="data/processed/feature_store/biome/ready_r04_v3.csv"
    )
    ap.add_argument(
        "--out",
        default="data/reference/validation/fitofisionomia_paired_v1.json",
    )
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-estimators", type=int, default=60)
    args = ap.parse_args()
    report = run_fitofisionomia_paired(
        args.csv, out_json=args.out, seed=args.seed,
        n_estimators=args.n_estimators,
    )
    summary = {
        "out": args.out,
        "n": report["n"],
        "decision": report["decision"],
        "schemes": {
            scheme: {
                "n_folds": block["n_folds"],
                "comparison_overall": block["comparison"]["overall"],
                "comparison_loso": None,
            }
            for scheme, block in report["fold_schemes"].items()
        },
        "registry_changed": report["registry_changed"],
        "champion": report["champion"],
        "retrain_executed": report["retrain_executed"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
