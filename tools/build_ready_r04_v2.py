"""Gera ready_r04_v2.csv + manifesto (D-T6), sem sobrescrever arquivos legados.

Uso:
  python tools/build_ready_r04_v2.py \
    --ready data/processed/feature_store/biome/ready.csv \
    --features data/processed/features/features_ready.csv \
    --out data/processed/feature_store/biome/ready_r04_v2.csv \
    --manifest data/processed/feature_store/biome/ready_r04_v2.manifest.json \
    --inventory-root data/processed/features/train_611_temporal
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biomass_model.target_export import (  # noqa: E402
    build_ready_r04_v2,
    build_ready_r04_v3,
    collect_historical_csv_inventory,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ready", required=True)
    parser.add_argument("--features", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--inventory-root", default=None)
    parser.add_argument("--generated-at", default=None)
    parser.add_argument("--export-version", choices=["ready_r04_v2", "ready_r04_v3"],
                        default="ready_r04_v2")
    parser.add_argument("--class-layer", default=None,
                        help="camada static.csv com mapbiomas_class (para v3)")
    args = parser.parse_args(argv)
    historical = (
        collect_historical_csv_inventory(args.inventory_root)
        if args.inventory_root else None
    )
    if args.export_version == "ready_r04_v3":
        manifest = build_ready_r04_v3(
            args.ready, args.out, args.manifest,
            class_layer_csv=args.class_layer,
            features_csv=args.features,
            historical_csvs=historical,
            generated_at=args.generated_at,
        )
    else:
        manifest = build_ready_r04_v2(
            args.ready, args.out, args.manifest,
            features_csv=args.features,
            historical_csvs=historical,
            generated_at=args.generated_at,
        )
    summary = {
        "output": manifest["output"],
        "target": manifest["target"]["definitions"],
        "n_woody_fallback_excluded": manifest["target"]["n_woody_fallback_excluded"],
        "plausibility": {
            "n": manifest["plausibility"]["n"],
            "n_flagged": manifest["plausibility"]["n_flagged"],
            "by_reason": manifest["plausibility"]["by_reason"],
        },
        "consistency": manifest["consistency"],
        "manifest": args.manifest,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
