"""Wrapper do pipeline operacional de preparacao de features.

A logica vive no pacote (`biomass_model.feature_prep.prepare_static_features`); este script
existe apenas para uso avulso. O comando operacional e `features-prepare` no CLI.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from biomass_model.feature_prep import prepare_static_features
from biomass_model.feature_store import FeatureStore


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--area", required=True)
    ap.add_argument("--root", default="data/processed/feature_store")
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--biome", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--size", type=int, default=64)
    ap.add_argument("--half-m", type=float, default=15.0)
    ap.add_argument("--history-start", type=int, default=2007)
    ap.add_argument("--work-dir", default="data/processed/batch_features")
    ap.add_argument("--default-year", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--ids", default=None)
    ap.add_argument("--max-cloud", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=1,
                    help="processos paralelos por observacao (1 = sequencial)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    store = FeatureStore(Path(args.root) / args.area)
    result = prepare_static_features(
        store, mapbiomas_dir=args.mapbiomas_dir, biome=args.biome, limit=args.limit,
        size=args.size, half_m=args.half_m, history_start=args.history_start,
        work_dir=args.work_dir, dry_run=args.dry_run, default_year=args.default_year,
        force=args.force, max_cloud=args.max_cloud, jobs=args.jobs,
        ids=[s.strip() for s in args.ids.split(",") if s.strip()] if args.ids else None,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
