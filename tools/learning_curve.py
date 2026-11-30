"""Curva de aprendizado com particoes espaciais fixas.

Diferente da versao exploratoria, aqui os folds de teste sao fixos (blocos
espaciais com buffer) e o tamanho de treino cresce de forma aninhada dentro de
cada fold. Assim a curva mede efeito de tamanho amostral, nao mudanca de CV.

Uso:
  python tools/learning_curve.py \
    --csv data/processed/features/features_ready_s1_prov.csv \
    --out-dir data/processed/features/learning_curve
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from biomass_model.training.field import (  # noqa: E402
    _baseline_predictions,
    _encode_categoricals,
    _feature_columns,
    _group_folds,
    _make_model,
    _metrics,
)
from biomass_model.validation.spatial import spatial_block_folds  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--sizes", default="10,20,30,40,50")
    ap.add_argument("--target", default="agb_mg_ha")
    ap.add_argument("--block-size-m", type=float, default=200000.0)
    ap.add_argument("--buffer-m", type=float, default=25000.0)
    ap.add_argument("--trees", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    df = df[[c for c in df.columns if not c.startswith("prov_")]]
    if "feature_na" in df.columns:
        df = df[~df["feature_na"].astype(bool)]
    df = df[np.isfinite(df[args.target])].reset_index(drop=True)
    if "mapbiomas_class" in df.columns:
        df = df[df["mapbiomas_class"].isin([3, 4])].reset_index(drop=True)
    df, _ = _encode_categoricals(df)
    features = _feature_columns(df)
    X = df[features].to_numpy(dtype="float64")
    y = df[args.target].to_numpy(dtype="float64")

    try:
        folds = spatial_block_folds(
            df, block_size_m=args.block_size_m, buffer_m=args.buffer_m,
            min_test=3,
        )
        cv_mode = "spatial_block_buffer"
    except ValueError as exc:
        folds = _group_folds(
            df, X, y, block_size_m=args.block_size_m,
            buffer_m=args.buffer_m, max_folds=20,
        )
        cv_mode = f"groupkfold ({exc})"

    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    rows = []
    for size in sizes:
        oof = np.full(len(df), np.nan)
        base = np.full(len(df), np.nan)
        for fold in folds:
            train_idx = np.asarray(fold["train_idx"], dtype=int)
            test_idx = np.asarray(fold["test_idx"], dtype=int)
            rng = np.random.default_rng(args.seed + int(fold["fold"]))
            permutation = rng.permutation(train_idx)
            sample = permutation[:min(size, len(permutation))]
            model = _make_model(
                "rf", n_estimators=args.trees, min_samples_leaf=3,
                seed=args.seed,
            )
            model.fit(X[sample], y[sample])
            oof[test_idx] = model.predict(X[test_idx])
            base[test_idx] = _baseline_predictions(
                df.iloc[sample], df.iloc[test_idx], args.target,
            )
        mask = np.isfinite(oof)
        metrics = _metrics(y[mask], oof[mask])
        baseline = _metrics(y[mask], base[mask])
        rows.append({
            "n_train_per_fold": size,
            "n_test": int(mask.sum()),
            "r2": metrics["r2"], "rmse": metrics["rmse"],
            "bias": metrics["bias"],
            "baseline_r2": baseline["r2"],
            "baseline_rmse": baseline["rmse"],
            "cv_mode": cv_mode,
        })

    table = pd.DataFrame(rows)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_dir / "learning_curve.csv", index=False, encoding="utf-8")
    (out_dir / "learning_curve.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(table["n_train_per_fold"], table["rmse"], marker="o",
            color="#2b6cb0", label="RF")
    ax.plot(table["n_train_per_fold"], table["baseline_rmse"], marker="s",
            linestyle="--", color="#c05621", label="baseline por estrato")
    ax.set_xlabel("UAs de treino por fold")
    ax.set_ylabel("RMSE (Mg/ha)")
    ax.set_title("Curva de aprendizado — folds espaciais fixos")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_dir / "learning_curve.png", dpi=180, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
