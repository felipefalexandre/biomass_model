"""Executa o benchmark diagnostico de arquiteturas (R-17) em ready_r04_v3."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biomass_model.architecture_benchmark import run_architecture_benchmark  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--trees", type=int, default=60)
    args = ap.parse_args(argv)
    report = run_architecture_benchmark(
        args.csv, out_json=args.out_json, seed=args.seed,
        n_estimators=args.trees,
    )
    summary = {
        "schema_version": report["schema_version"],
        "n": report["n"],
        "winner": report["winner"],
        "decision": report["decision"],
        "schemes": {
            scheme: {
                "n_folds": info["n_folds"],
                "candidates": {
                    name: {"overall": item["overall"],
                           "oof_coverage": item["oof_coverage"]}
                    for name, item in info["candidates"].items()
                },
            }
            for scheme, info in report["fold_schemes"].items()
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
