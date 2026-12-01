"""Experimento de alta biomassa: transformacao do alvo e pesos.

Motivacao: o modelo S2 atual subestima Maraca (2019) em ~96 Mg/ha. Aqui testamos
variantes que podem reduzir esse vies sem usar Maraca no treino:

- alvo bruto;
- log1p(AGB);
- sqrt(AGB);
- pesos maiores para AGB alta;
- treino somente Amazonia (com e sem log).

Maraca permanece 100% holdout. Tambem reportamos a CV espacial no IFN para
verificar se a variante degrada o desempenho in-domain.

Uso:
  python tools/high_biomass_experiment.py \
    --train data/processed/features/features_best.csv \
    --holdout data/processed/validation_base/maraca_features.csv \
    --out-dir data/processed/features/high_biomass
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from biomass_model.training.field import (  # noqa: E402
    _encode_categoricals,
    _feature_columns,
)
from biomass_model.validation.ceos import ceos_metrics  # noqa: E402
from biomass_model.validation.spatial import spatial_block_folds  # noqa: E402


def _add_categories(test: pd.DataFrame, levels: dict[str, list[str]]) -> pd.DataFrame:
    out = test.copy()
    for column, categories in levels.items():
        if column not in out.columns:
            continue
        values = out[column].fillna("unknown").astype(str)
        for category in categories:
            out[f"cat_{column}_{category}"] = (values == category).astype("float64")
    return out


def _fit_predict(
    train_x, train_y, test_x, *, transform: str, weights: str | None,
    seed: int = 42,
) -> np.ndarray:
    if transform == "log":
        y_fit = np.log1p(train_y)
    elif transform == "sqrt":
        y_fit = np.sqrt(train_y)
    else:
        y_fit = train_y
    sample_weight = None
    if weights == "high":
        sample_weight = 1.0 + train_y / 100.0
    model = RandomForestRegressor(
        n_estimators=400, min_samples_leaf=3, n_jobs=-1, random_state=seed,
    )
    model.fit(train_x, y_fit, sample_weight=sample_weight)
    pred = model.predict(test_x)
    if transform == "log":
        pred = np.expm1(pred)
    elif transform == "sqrt":
        pred = np.square(pred)
    return np.clip(pred, 0, None)


def _cv_metrics(train, x, y, *, transform, weights, folds, seed=42):
    oof = np.full(len(train), np.nan)
    for fold in folds:
        tr = np.asarray(fold["train_idx"], dtype=int)
        te = np.asarray(fold["test_idx"], dtype=int)
        oof[te] = _fit_predict(
            x[tr], y[tr], x[te], transform=transform, weights=weights, seed=seed,
        )
    mask = np.isfinite(oof)
    return ceos_metrics(y[mask], oof[mask])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--train", required=True)
    ap.add_argument("--holdout", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--block-size-m", type=float, default=200000.0)
    ap.add_argument("--buffer-m", type=float, default=25000.0)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    train = pd.read_csv(args.train)
    holdout = pd.read_csv(args.holdout)
    train = train[train["feature_na"].astype(bool).eq(False)] if "feature_na" in train else train
    holdout = holdout[holdout["feature_na"].astype(bool).eq(False)] if "feature_na" in holdout else holdout

    train_enc, levels = _encode_categoricals(train)
    holdout_enc = _add_categories(holdout, levels)
    features = _feature_columns(train_enc)
    missing = [c for c in features if c not in holdout_enc.columns]
    if missing:
        raise SystemExit(f"holdout sem features: {missing}")

    x_train = train_enc[features].to_numpy(dtype="float64")
    y_train = train_enc["agb_mg_ha"].to_numpy(dtype="float64")
    x_hold = holdout_enc[features].to_numpy(dtype="float64")
    y_hold = holdout_enc["agb_mg_ha"].to_numpy(dtype="float64")

    variants = {
        "raw_all": ("none", None, "all"),
        "log_all": ("log", None, "all"),
        "sqrt_all": ("sqrt", None, "all"),
        "weight_all": ("none", "high", "all"),
        "raw_amazon": ("none", None, "amazon"),
        "log_amazon": ("log", None, "amazon"),
    }
    try:
        folds_all = spatial_block_folds(
            train, block_size_m=args.block_size_m, buffer_m=args.buffer_m,
            min_test=3,
        )
    except ValueError:
        folds_all = []

    amazon_mask = train_enc["biome"].astype(str).eq("Amazônia").to_numpy()
    rows = []
    predictions = []
    for name, (transform, weights, subset) in variants.items():
        if subset == "amazon":
            mask = amazon_mask
            if mask.sum() < 15:
                continue
            x_fit, y_fit = x_train[mask], y_train[mask]
            folds = []
        else:
            x_fit, y_fit = x_train, y_train
            folds = folds_all
        pred = _fit_predict(
            x_fit, y_fit, x_hold, transform=transform, weights=weights,
            seed=args.seed,
        )
        hold = ceos_metrics(y_hold, pred)
        cv = _cv_metrics(
            train, x_train, y_train, transform=transform, weights=weights,
            folds=folds, seed=args.seed,
        ) if folds else {}
        rows.append({
            "variant": name,
            "transform": transform,
            "weights": weights or "",
            "subset": subset,
            "holdout_n": hold["n"],
            "holdout_bias": hold["systematic_deviation"],
            "holdout_rmsd": hold["rmsd"],
            "holdout_mae": hold["mae"],
            "holdout_r2": hold["r2"],
            "holdout_slope": hold["slope"],
            "cv_r2": cv.get("r2", np.nan),
            "cv_rmsd": cv.get("rmsd", np.nan),
            "cv_bias": cv.get("systematic_deviation", np.nan),
        })
        for site, obs, p in zip(holdout_enc["site"], y_hold, pred):
            predictions.append({"variant": name, "site": site,
                                "observed": obs, "predicted": p})

    table = pd.DataFrame(rows).sort_values("holdout_rmsd")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_dir / "experiment.csv", index=False, encoding="utf-8")
    pd.DataFrame(predictions).to_csv(
        out_dir / "predictions.csv", index=False, encoding="utf-8"
    )
    (out_dir / "experiment.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(table["variant"], table["holdout_rmsd"], color="#c53030", alpha=0.8,
            label="RMSD Maracá")
    ax.axvline(0, color="#4b5563", linewidth=1)
    ax.set_xlabel("RMSD no holdout Maracá (Mg/ha)")
    ax.set_title("Experimento de alta biomassa: RMSD no holdout")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_dir / "experiment.png", dpi=180, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
