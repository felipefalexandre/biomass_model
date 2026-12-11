"""Restaura os metadados de Maraca no feature store (perdidos no CSV de features).

As 9 linhas `maraca:*` foram registradas a partir de um CSV so com features, entao
`source`, `support_area_ha`, `location_accuracy_m`, `method`, `allometric_equation`,
licenca e incerteza ficaram NaN. Este script preenche os campos vazios a partir de
`maraca_canonical.csv` pelo `site`, sem tocar em AGB/coordenadas/features.

Uso:
  python tools/repair_maraca_metadata.py \
    --store data/processed/feature_store/biome \
    --canonical data/processed/validation_base/maraca_canonical.csv

`--dry-run` mostra o que seria preenchido e nao grava.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from biomass_model.feature_store import FeatureStore
from biomass_model.validation_base import MARACA_METADATA, attach_maraca_metadata


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", default="data/processed/feature_store/biome")
    ap.add_argument(
        "--canonical",
        default="data/processed/validation_base/maraca_canonical.csv")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    store = FeatureStore(Path(args.store))
    observations = store.observations()
    mask = observations["observation_id"].astype(str).str.startswith("maraca:")
    if not mask.any():
        raise SystemExit("store sem linhas maraca:*")

    before = observations.loc[mask].copy()
    fixed = attach_maraca_metadata(before, args.canonical)
    columns = [c for c in MARACA_METADATA if c in fixed.columns]
    filled = {
        column: int(before[column].isna().sum() - fixed[column].isna().sum())
        if column in before.columns else int(fixed[column].notna().sum())
        for column in columns
    }
    summary = {
        "store": str(args.store),
        "n_maraca": int(mask.sum()),
        "filled": {k: v for k, v in filled.items() if v},
        "dry_run": bool(args.dry_run),
    }

    if not args.dry_run:
        store.register_observations(fixed)
        after = store.observations()
        after = after[after["observation_id"].astype(str).str.startswith("maraca:")]
        summary["remaining_nan"] = {
            column: int(after[column].isna().sum())
            for column in columns if column in after.columns
        }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
