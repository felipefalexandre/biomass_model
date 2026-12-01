"""E8/E9: modelo global vs por bioma vs por classe vs parcialmente agrupado.

Objetivo: comparar, sob a mesma CV espacial e com Maraca como holdout:

- global com categoricas de bioma/grupo (modelo atual);
- global sem categoricas (apenas fisico);
- por bioma;
- por classe MapBiomas (3/4);
- hierarquico com prior de estrato (partial pooling biome x classe);
- por estrato (bioma x classe) com fallback global.

O prior de estrato e uma media encolhida:
  prior = (n * mean_estrato + k * mean_global) / (n + k)
e e calculado somente no treino de cada fold (sem vazamento).

Uso:
  python tools/e8_e9_biome_hierarchy.py \
    --train data/processed/features/features_ready.csv \
    --holdout data/processed/validation_base/maraca_features.csv \
    --out-dir data/processed/features/e8_e9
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

STRATUM = ["biome", "mapbiomas_class"]


def _add_categories(test: pd.DataFrame, levels: dict[str, list[str]]) -> pd.DataFrame:
    out = test.copy()
    for column, categories in levels.items():
        if column not in out.columns:
            continue
        values = out[column].fillna("unknown").astype(str)
        for category in categories:
            out[f"cat_{column}_{category}"] = (values == category).astype("float64")
    return out


def _stratum(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["biome"].astype(str) + "|"
        + frame["mapbiomas_class"].astype(str).str.replace(r"\.0$", "", regex=True)
    )


def _prior_values(train: pd.DataFrame, k: float) -> tuple[pd.Series, float]:
    global_mean = float(train["agb_mg_ha"].mean())
    stats = train.groupby(_stratum(train))["agb_mg_ha"].agg(["mean", "size"])
    prior = (stats["mean"] * stats["size"] + k * global_mean) / (stats["size"] + k)
    return prior, global_mean


def _add_prior(
    train: pd.DataFrame, test: pd.DataFrame, k: float = 10.0,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    prior, global_mean = _prior_values(train, k)
    train = train.copy()
    test = test.copy()
    train["stratum_prior"] = _stratum(train).map(prior).fillna(global_mean)
    test["stratum_prior"] = _stratum(test).map(prior).fillna(global_mean)
    return train, test, ["stratum_prior"]


def _model(seed: int = 42) -> RandomForestRegressor:
    return RandomForestRegressor(
        n_estimators=400, min_samples_leaf=3, n_jobs=-1, random_state=seed,
    )


def _fit_predict(train_x, train_y, test_x, seed=42):
    model = _model(seed)
    model.fit(train_x, train_y)
    return np.clip(model.predict(test_x), 0, None)


def _grouped_predict(
    train: pd.DataFrame, test: pd.DataFrame, features: list[str],
    group_col: str, *, min_n: int = 10, seed: int = 42,
) -> np.ndarray:
    global_model = _model(seed)
    global_model.fit(train[features], train["agb_mg_ha"])
    pred = np.full(len(test), np.nan)
    for i, row in enumerate(test.itertuples(index=False)):
        group = getattr(row, group_col)
        sub = train[train[group_col] == group]
        if len(sub) >= min_n:
            model = _model(seed)
            model.fit(sub[features], sub["agb_mg_ha"])
            pred[i] = float(model.predict(test.iloc[[i]][features])[0])
        else:
            pred[i] = float(global_model.predict(test.iloc[[i]][features])[0])
    return np.clip(pred, 0, None)


def _scenario_predictions(
    train: pd.DataFrame, test: pd.DataFrame, features: list[str],
    scenario: str, *, seed: int = 42,
) -> np.ndarray:
    if scenario == "global_cat":
        return _fit_predict(train[features], train["agb_mg_ha"],
                            test[features], seed)
    if scenario == "global_nocat":
        cols = [c for c in features if not c.startswith("cat_")]
        return _fit_predict(train[cols], train["agb_mg_ha"],
                            test[cols], seed)
    if scenario == "per_biome":
        return _grouped_predict(train, test, features, "biome",
                                min_n=10, seed=seed)
    if scenario == "per_class":
        return _grouped_predict(train, test, features, "mapbiomas_class",
                                min_n=10, seed=seed)
    if scenario == "hierarchical_prior":
        tr, te, extra = _add_prior(train, test)
        cols = features + extra
        return _fit_predict(tr[cols], tr["agb_mg_ha"], te[cols], seed)
    if scenario == "per_stratum":
        train = train.copy()
        test = test.copy()
        train["stratum_key"] = _stratum(train)
        test["stratum_key"] = _stratum(test)
        return _grouped_predict(train, test, features, "stratum_key",
                                min_n=10, seed=seed)
    raise KeyError(scenario)


def _cv(train: pd.DataFrame, features: list[str], scenario: str,
        folds: list[dict], seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    oof = np.full(len(train), np.nan)
    for fold in folds:
        tr = train.iloc[fold["train_idx"]]
        te = train.iloc[fold["test_idx"]]
        oof[fold["test_idx"]] = _scenario_predictions(
            tr, te, features, scenario, seed=seed,
        )
    return oof, train["agb_mg_ha"].to_numpy(dtype="float64")


def _summary(y, pred) -> dict:
    m = ceos_metrics(y, pred)
    return {
        "n": m["n"], "bias": m["systematic_deviation"], "rmsd": m["rmsd"],
        "mae": m["mae"], "r2": m["r2"], "slope": m["slope"],
    }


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
    if "feature_na" in train:
        train = train[~train["feature_na"].astype(bool)]
    if "feature_na" in holdout:
        holdout = holdout[~holdout["feature_na"].astype(bool)]
    train = train[train["agb_mg_ha"].notna()].reset_index(drop=True)
    holdout = holdout[holdout["agb_mg_ha"].notna()].reset_index(drop=True)
    train_enc, levels = _encode_categoricals(train)
    holdout_enc = _add_categories(holdout, levels)
    features = _feature_columns(train_enc)
    missing = [c for c in features if c not in holdout_enc.columns]
    if missing:
        raise SystemExit(f"holdout sem features: {missing}")

    folds = spatial_block_folds(
        train, block_size_m=args.block_size_m, buffer_m=args.buffer_m,
        min_test=3,
    )
    scenarios = [
        "global_cat", "global_nocat", "per_biome", "per_class",
        "hierarchical_prior", "per_stratum",
    ]
    rows, oof_frames = [], {}
    for scenario in scenarios:
        oof, y = _cv(train_enc, features, scenario, folds, seed=args.seed)
        mask = np.isfinite(oof)
        overall = _summary(y[mask], oof[mask])
        amazon = _summary(
            y[mask & train_enc["biome"].astype(str).eq("Amazônia").to_numpy()],
            oof[mask & train_enc["biome"].astype(str).eq("Amazônia").to_numpy()],
        )
        # Holdout: treina em todo o IFN e aplica em Maraca.
        pred_hold = _scenario_predictions(
            train_enc, holdout_enc, features, scenario, seed=args.seed,
        )
        hold = _summary(
            holdout_enc["agb_mg_ha"].to_numpy(dtype="float64"), pred_hold,
        )
        rows.append({
            "scenario": scenario,
            "cv_n": overall["n"],
            "cv_r2": overall["r2"],
            "cv_rmsd": overall["rmsd"],
            "cv_bias": overall["bias"],
            "cv_amazon_r2": amazon["r2"],
            "cv_amazon_rmsd": amazon["rmsd"],
            "holdout_bias": hold["bias"],
            "holdout_rmsd": hold["rmsd"],
            "holdout_mae": hold["mae"],
            "holdout_r2": hold["r2"],
            "holdout_slope": hold["slope"],
        })
        oof_frames[scenario] = oof

    table = pd.DataFrame(rows).sort_values("holdout_rmsd")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_dir / "e8_e9.csv", index=False, encoding="utf-8")
    (out_dir / "e8_e9.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    for scenario, oof in oof_frames.items():
        pd.DataFrame({
            "observation_id": train_enc["observation_id"],
            "biome": train_enc["biome"],
            "mapbiomas_class": train_enc["mapbiomas_class"],
            "observed": train_enc["agb_mg_ha"],
            "predicted": oof,
            "scenario": scenario,
        }).to_csv(out_dir / f"oof_{scenario}.csv", index=False, encoding="utf-8")

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].barh(table["scenario"], table["holdout_rmsd"], color="#c53030",
                 alpha=0.85)
    axes[0].set_xlabel("RMSD no holdout Maracá (Mg/ha)")
    axes[0].set_title("E8/E9: erro independente")
    axes[1].barh(table["scenario"], table["holdout_bias"], color="#2b6cb0",
                 alpha=0.85)
    axes[1].axvline(0, color="#4b5563", linewidth=1)
    axes[1].set_xlabel("Viés no holdout Maracá (Mg/ha)")
    axes[1].set_title("E8/E9: viés")
    for ax in axes:
        ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_dir / "e8_e9.png", dpi=180, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
