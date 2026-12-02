"""Manifesto de folds espaciais buffered (IDs, fold, cobertura OOF) para auditoria.

Uso:
  python tools/build_folds_manifest.py \
    --table amazon_maraca=data/processed/features/biome_models/amazon_maraca.csv \
    --table cerrado=data/processed/features/biome_models/cerrado.csv \
    --out-csv data/reference/audit/folds_manifest.csv \
    --out-json data/reference/audit/folds_manifest.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.validation.spatial import assign_spatial_blocks, spatial_cv_folds


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--table", action="append", required=True, help="nome=caminho.csv")
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--block-size-m", type=float, default=200_000.0)
    ap.add_argument("--buffer-m", type=float, default=25_000.0)
    ap.add_argument("--max-folds", type=int, default=20)
    args = ap.parse_args()

    rows, summaries = [], []
    for item in args.table:
        name, path = item.split("=", 1)
        df = pd.read_csv(path).reset_index(drop=True)
        data = assign_spatial_blocks(df, block_size_m=args.block_size_m)
        folds, mode = spatial_cv_folds(
            df, block_size_m=args.block_size_m, buffer_m=args.buffer_m,
            max_folds=args.max_folds,
        )
        fold_of = np.full(len(df), -1, dtype=int)
        n_train = np.full(len(df), -1, dtype=int)
        n_test = np.full(len(df), -1, dtype=int)
        for fold in folds:
            test_idx = np.asarray(fold["test_idx"], dtype=int)
            fold_of[test_idx] = int(fold["fold"])
            n_train[test_idx] = int(fold["n_train"])
            n_test[test_idx] = int(fold["n_test"])
        for i, r in df.iterrows():
            rows.append({
                "dataset": name,
                "row": i,
                "observation_id": r.get("observation_id", ""),
                "site": r.get("site", ""),
                "lon": r.get("lon", np.nan),
                "lat": r.get("lat", np.nan),
                "block_id": data.loc[i, "block_id"],
                "fold": int(fold_of[i]),
                "is_test": bool(fold_of[i] >= 0),
                "n_train": int(n_train[i]),
                "n_test": int(n_test[i]),
            })
        oof = int((fold_of >= 0).sum())
        coverage = oof / max(len(df), 1)
        blockers = []
        if coverage < 0.8:
            blockers.append(f"OOF coverage {coverage:.2f} < 0.8")
        if "no_buffer" in mode:
            blockers.append("CV sem buffer")
        summaries.append({
            "dataset": name, "csv": path, "n_rows": int(len(df)),
            "n_oof": oof, "oof_coverage": coverage,
            "n_folds": len(folds), "n_blocks": int(data["block_id"].nunique()),
            "cv_mode": mode, "block_size_m": args.block_size_m,
            "buffer_m": args.buffer_m, "max_folds": args.max_folds,
            "promotion_ready": len(blockers) == 0, "promotion_blockers": blockers,
        })

    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out_csv, index=False, encoding="utf-8")
    out_json = Path(args.out_json); out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps({"datasets": summaries}, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    print(json.dumps({"datasets": summaries}, indent=2, ensure_ascii=False))
    print("CSV:", out_csv, "| JSON:", out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
