"""Executa o estudo R-08 (calibracao/regressao a media) no ready_r04_v3."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biomass_model.calibration_study import run_calibration_study  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--trees", type=int, default=60)
    args = ap.parse_args(argv)
    report = run_calibration_study(
        args.csv, out_json=args.out_json, seed=args.seed,
        n_estimators=args.trees,
    )
    summary = {
        "schema_version": report["schema_version"],
        "n": report["n"],
        "schemes": {
            scheme: {
                "n_folds": info["n_folds"],
                "candidates": {
                    name: {
                        "overall": cand["overall"],
                        "oof_coverage": cand["oof_coverage"],
                    }
                    for name, cand in info["candidates"].items()
                },
            }
            for scheme, info in report["fold_schemes"].items()
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
