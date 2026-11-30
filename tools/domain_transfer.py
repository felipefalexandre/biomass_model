"""Teste de transferencia de dominio: treina em um bioma e testa no outro.

Sem a categorica de bioma (que nao existe no dominio retido), mantendo o grupo
fitofisionomico. Mede se as features fisicas generalizam entre Amazonia e Cerrado.

Uso:
  python tools/domain_transfer.py \
    --csv data/processed/features/features_ready_s1.csv \
    --out-dir data/processed/features/domain_transfer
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
from sklearn.ensemble import RandomForestRegressor  # noqa: E402

from biomass_model.training.field import (  # noqa: E402
    _baseline_predictions,
    _encode_categoricals,
    _feature_columns,
)


def _metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    mask = np.isfinite(y) & np.isfinite(pred)
    y, pred = y[mask], pred[mask]
    if not len(y):
        return {"n": 0, "r2": float("nan"), "rmse": float("nan"),
                "mae": float("nan"), "bias": float("nan")}
    resid = pred - y
    ss_res = float((resid ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {
        "n": int(len(y)),
        "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan"),
        "rmse": float(np.sqrt((resid ** 2).mean())),
        "mae": float(np.abs(resid).mean()),
        "bias": float(resid.mean()),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--target", default="agb_mg_ha")
    ap.add_argument("--trees", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    df = df[[c for c in df.columns if not c.startswith("prov_")]]
    if "feature_na" in df.columns:
        df = df[~df["feature_na"].astype(bool)]
    df = df[df[args.target].notna()].reset_index(drop=True)
    df = df.drop(columns=[c for c in ("biome",) if c in df.columns])
    df, _ = _encode_categoricals(df, columns=("fitofisionomia_group",))
    features = _feature_columns(df)
    X = df[features].to_numpy(dtype="float64")
    y = df[args.target].to_numpy(dtype="float64")
    biomes = pd.read_csv(args.csv)["biome"].astype(str).to_numpy()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, predictions = [], []
    for held in sorted(set(biomes)):
        test = biomes == held
        train = ~test
        if test.sum() < 5 or train.sum() < 10:
            rows.append({"held_out": held, "n_train": int(train.sum()),
                         "n_test": int(test.sum()), "error": "amostra insuficiente"})
            continue
        model = RandomForestRegressor(
            n_estimators=args.trees, min_samples_leaf=3,
            n_jobs=-1, random_state=args.seed,
        )
        model.fit(X[train], y[train])
        pred = model.predict(X[test])
        baseline = _baseline_predictions(
            df.loc[train], df.loc[test], args.target,
        )
        metrics = _metrics(y[test], pred)
        base_metrics = _metrics(y[test], baseline)
        rows.append({
            "held_out": held,
            "n_train": int(train.sum()),
            "n_test": int(test.sum()),
            **metrics,
            "baseline_r2": base_metrics["r2"],
            "baseline_rmse": base_metrics["rmse"],
        })
        predictions.append(pd.DataFrame({
            "held_out": held, "observed": y[test], "predicted": pred,
            "baseline": baseline,
        }))

    table = pd.DataFrame(rows)
    table.to_csv(out_dir / "domain_transfer.csv", index=False, encoding="utf-8")
    (out_dir / "domain_transfer.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if predictions:
        pred = pd.concat(predictions, ignore_index=True)
        fig, axes = plt.subplots(1, len(predictions), figsize=(6 * len(predictions), 5))
        if len(predictions) == 1:
            axes = [axes]
        for ax, (held, group) in zip(axes, pred.groupby("held_out")):
            ax.scatter(group["observed"], group["predicted"], s=42, alpha=0.8,
                       color="#2b6cb0", label="RF")
            ax.scatter(group["observed"], group["baseline"], s=28, alpha=0.5,
                       color="#c05621", label="baseline")
            lim = [0, max(group["observed"].max(), group["predicted"].max()) * 1.08]
            ax.plot(lim, lim, "--", color="#4b5563", linewidth=1)
            ax.set_xlim(lim)
            ax.set_ylim(lim)
            ax.set_xlabel("AGB observada (Mg/ha)")
            ax.set_ylabel("AGB predita (Mg/ha)")
            ax.set_title(f"Treino fora de {held} (n={len(group)})")
            ax.legend(fontsize=9)
            ax.grid(alpha=0.2)
        fig.suptitle("Transferência entre biomas — sem categórica de bioma",
                     fontsize=15, fontweight="bold")
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        fig.savefig(out_dir / "domain_transfer.png", dpi=180, facecolor="white")
        plt.close(fig)
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
