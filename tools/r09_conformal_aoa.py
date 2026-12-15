"""Relatorio R-09: conformal (cross/cv+/grouped) e AOA por grupo em OOF real."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer

from biomass_model.applicability.aoa import characterize_aoa, fit_aoa, score_aoa
from biomass_model.calibration_study import (
    _compute_folds,
    _fit_predict_base,
    select_features,
)
from biomass_model.uncertainty.conformal import (
    cross_conformal,
    cv_plus,
    grouped_conformal,
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--trees", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)
    frame = pd.read_csv(args.csv).reset_index(drop=True)
    target = "agb_total_mg_ha"
    frame = frame[np.isfinite(pd.to_numeric(frame[target], errors="coerce"))].reset_index(drop=True)
    folds = _compute_folds(frame, fold_scheme="spatial")
    pred = np.full(len(frame), np.nan)
    fold_id = np.full(len(frame), -1)
    aoa_dist = np.full(len(frame), np.nan)
    aoa_inside = np.zeros(len(frame), dtype=bool)
    for fi, fold in enumerate(folds):
        train = frame.loc[fold["train_idx"]]
        test = frame.loc[fold["test_idx"]]
        feats = select_features(train)
        Xtr = train[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xte = test[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        imp = SimpleImputer(strategy="median")
        Xtr = imp.fit_transform(Xtr)
        Xte = imp.transform(Xte)
        ytr = pd.to_numeric(train[target], errors="coerce").to_numpy(float)
        pred[test.index] = _fit_predict_base(
            Xtr, ytr, Xte, mode_y="raw", weighting="none",
            seed=args.seed, n_estimators=args.trees,
        )
        fold_id[test.index] = fi
        aoa = fit_aoa(Xtr, quantile=0.95)
        d, inside = score_aoa(aoa, Xte)
        aoa_dist[test.index] = d
        aoa_inside[test.index] = inside
    out = frame.copy()
    out["pred"] = pred
    out["fold"] = fold_id
    _, cross_summary = cross_conformal(
        out, target_col=target, pred_col="pred", fold_col="fold", coverage=0.90,
    )
    _, cv_summary = cv_plus(
        out, target_col=target, pred_col="pred", fold_col="fold", coverage=0.90,
    )
    grouped_df, grouped_summary = grouped_conformal(
        out, target_col=target, pred_col="pred", fold_col="fold",
        group_col="biome", coverage=0.90, min_calibration=5,
    )
    errors = np.abs(out["pred"].to_numpy(float) - out[target].to_numpy(float))
    aoa_summary = characterize_aoa(
        aoa_dist, aoa_inside, errors=errors,
        groups=out["biome"].astype(str).to_numpy(),
    )
    report = {
        "schema_version": "r09_conformal_aoa_v1",
        "csv": args.csv,
        "n": int(len(out)),
        "trees": int(args.trees),
        "cross_conformal": cross_summary,
        "cv_plus": cv_summary,
        "grouped_conformal": grouped_summary,
        "aoa": aoa_summary,
        "limitations": [
            "OOF espacial interno; aceite 85-95% em sitios independentes pendente de R-06.",
            "AOA e conformal usam o mesmo OOF surrogate; nao substituem validacao externa.",
            "Incerteza de modelo (entropy/margin) nao e IC de AGB.",
        ],
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8",
    )
    summary = {
        "n": report["n"],
        "cross": cross_summary["overall"],
        "cv_plus": cv_summary["overall"],
        "grouped": grouped_summary["overall"],
        "grouped_by_biome": grouped_summary["by_group"],
        "aoa": {k: aoa_summary[k] for k in (
            "n", "coverage_fraction", "n_inside", "n_outside",
            "error_inside_mean_abs", "error_outside_mean_abs",
            "error_ratio_outside_inside")},
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
