"""Estudo R-08: regressao a media e calibracao dentro dos folds (D-T14).

Nunca ajusta transformacao/pre-processamento/calibracao no fold de teste:
selecao de features, imputacao, modelo e calibrador usam apenas o treino do
fold (calibradores usam OOF interno do treino). Avalia baseline vs log target,
pesos/oversampling de alta biomassa, calibracao linear/Isotonica/quantilica e
reporta slope/intercepto/sd_ratio, viés por faixa/decile/classe/fold e
cobertura de IC90. Validação independente fica pendente de R-06.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import KFold

from .uncertainty.conformal import conformal_quantile_finite
from .validation.spatial import leave_one_source_out_folds, spatial_cv_folds

STUDY_SCHEMA_VERSION = "calibration_study_v1"
FEATURE_PREFIXES = ("s2_", "clim_", "era5_", "mb_")
FEATURE_EXACT = ("elev", "slope", "aspect")
CANDIDATES = (
    "baseline",
    "log_target",
    "high_weight",
    "high_oversample",
    "linear_calibration",
    "isotonic_calibration",
    "quantile_calibration",
)


def select_features(frame: pd.DataFrame, *, min_coverage: float = 0.95) -> list[str]:
    cols = []
    for col in frame.columns:
        if not (col.startswith(FEATURE_PREFIXES) or col in FEATURE_EXACT):
            continue
        numeric = pd.to_numeric(frame[col], errors="coerce")
        if numeric.notna().mean() >= min_coverage:
            cols.append(col)
    return cols


def _model(seed: int, n_estimators: int = 60):
    return RandomForestRegressor(
        n_estimators=int(n_estimators), min_samples_leaf=3, max_depth=12,
        random_state=int(seed), n_jobs=-1,
    )


def _transform_y(y, mode):
    y = np.asarray(y, dtype="float64")
    if mode == "log_target":
        return np.log1p(np.maximum(y, 0.0))
    return y


def _inverse_y(y, mode):
    y = np.asarray(y, dtype="float64")
    if mode == "log_target":
        return np.expm1(np.maximum(y, 0.0))
    return y


def _sample_weights(y, mode):
    y = np.asarray(y, dtype="float64")
    if mode == "high_weight":
        q75 = float(np.quantile(y, 0.75)) if len(y) else 0.0
        return np.where(y >= q75, 4.0, 1.0)
    return None


def _fit_predict_base(
    X_train, y_train, X_test, *, mode_y: str, weighting: str,
    seed: int, n_estimators: int,
):
    X_train = np.asarray(X_train, dtype="float64")
    X_test = np.asarray(X_test, dtype="float64")
    y_train = np.asarray(y_train, dtype="float64")
    if weighting == "high_oversample":
        q75 = float(np.quantile(y_train, 0.75)) if len(y_train) else 0.0
        high = np.nonzero(y_train >= q75)[0]
        if len(high):
            X_train = np.vstack([X_train, X_train[high], X_train[high]])
            y_train = np.concatenate([y_train, y_train[high], y_train[high]])
    y_fit = _transform_y(y_train, mode_y)
    weights = _sample_weights(y_fit, weighting)
    model = _model(seed, n_estimators)
    if weights is not None:
        model.fit(X_train, y_fit, sample_weight=weights)
    else:
        model.fit(X_train, y_fit)
    pred = model.predict(X_test)
    return _inverse_y(pred, mode_y)


def _fit_calibrator(pred_cal, y_cal, method: str):
    p = np.asarray(pred_cal, dtype="float64")
    y = np.asarray(y_cal, dtype="float64")
    if method == "linear_calibration":
        X = np.column_stack([p, np.ones(len(p))])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        return ("linear", lambda q, c=coef: c[0] * np.asarray(q) + c[1], coef.tolist())
    if method == "isotonic_calibration":
        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(p, y)
        return ("isotonic", lambda q, m=iso: m.predict(np.asarray(q)), None)
    if method == "quantile_calibration":
        probs = np.linspace(0.0, 1.0, 11)
        p_q = np.quantile(p, probs)
        y_q = np.quantile(y, probs)
        p_q = np.maximum.accumulate(p_q)
        y_q = np.maximum.accumulate(y_q)
        p_q = np.unique(p_q)
        y_q = np.interp(np.linspace(0, 1, len(p_q)), probs, y_q)
        return ("quantile", lambda q, pq=p_q, yq=y_q: np.interp(
            np.asarray(q), pq, yq), None)
    return (None, lambda q: np.asarray(q), None)


def _calibration_fit_predict(
    X_train, y_train, X_test, method, *, mode_y, weighting, seed,
    n_estimators, inner_folds=2,
):
    kf = KFold(n_splits=inner_folds, shuffle=True, random_state=seed)
    pred_parts, y_parts, idx_parts = [], [], []
    X_train = np.asarray(X_train, dtype="float64")
    y_train = np.asarray(y_train, dtype="float64")
    for tr, va in kf.split(X_train):
        pred_val = _fit_predict_base(
            X_train[tr], y_train[tr], X_train[va], mode_y=mode_y,
            weighting=weighting, seed=seed, n_estimators=n_estimators,
        )
        pred_parts.append(pred_val)
        y_parts.append(y_train[va])
        idx_parts.append(va)
    pred_cal = np.concatenate(pred_parts)
    y_cal = np.concatenate(y_parts)
    _, apply_fn, params = _fit_calibrator(pred_cal, y_cal, method)
    pred_test = _fit_predict_base(
        X_train, y_train, X_test, mode_y=mode_y, weighting=weighting,
        seed=seed, n_estimators=n_estimators,
    )
    return apply_fn(pred_test), params


def _metrics(y, pred, lo=None, hi=None):
    y = np.asarray(y, dtype="float64")
    pred = np.asarray(pred, dtype="float64")
    mask = np.isfinite(y) & np.isfinite(pred)
    y, pred = y[mask], pred[mask]
    if len(y) == 0:
        return {"n": 0}
    residual = pred - y
    ss_res = float((residual ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    slope, intercept = (np.polyfit(y, pred, 1)
                        if len(y) >= 2 and np.ptp(y) > 0 else (None, None))
    sd_obs = float(np.std(y))
    sd_pred = float(np.std(pred))
    out = {
        "n": int(len(y)),
        "slope": float(slope) if slope is not None else None,
        "intercept": float(intercept) if intercept is not None else None,
        "sd_ratio": float(sd_pred / sd_obs) if sd_obs > 0 else None,
        "bias": float(residual.mean()),
        "rmse": float(np.sqrt((residual ** 2).mean())),
        "mae": float(np.abs(residual).mean()),
        "r2": (1.0 - ss_res / ss_tot if ss_tot > 0 else None),
    }
    if lo is not None and hi is not None:
        lo = np.asarray(lo, dtype="float64")[mask]
        hi = np.asarray(hi, dtype="float64")[mask]
        valid = np.isfinite(lo) & np.isfinite(hi)
        if valid.any():
            out["ic90_coverage"] = float(((y[valid] >= lo[valid])
                                          & (y[valid] <= hi[valid])).mean())
            out["ic90_width"] = float((hi[valid] - lo[valid]).mean())
        else:
            out["ic90_coverage"] = None
            out["ic90_width"] = None
    return out


def _metrics_breakdown(df_oof: pd.DataFrame, *, target_col="agb_total_mg_ha",
                       pred_col="pred", lo_col="lo", hi_col="hi"):
    metrics = _metrics(df_oof[target_col], df_oof[pred_col],
                       df_oof[lo_col], df_oof[hi_col])
    by_range = []
    edges = [0.0, 50.0, 100.0, 150.0, np.inf]
    values = pd.to_numeric(df_oof[target_col], errors="coerce").to_numpy(float)
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (values >= low) & (values < high)
        if mask.any():
            sub = _metrics(df_oof.loc[mask, target_col], df_oof.loc[mask, pred_col],
                           df_oof.loc[mask, lo_col], df_oof.loc[mask, hi_col])
            sub.update({"range": f"{low:g}-{high:g}" if np.isfinite(high) else f">={low:g}"})
            by_range.append(sub)
    by_decile = []
    if len(df_oof) >= 10:
        deciles = pd.qcut(pd.Series(values), 10, labels=False, duplicates="drop")
        for dec in sorted(pd.Series(deciles).dropna().unique()):
            mask = deciles == dec
            if not np.any(mask):
                continue
            sub = _metrics(df_oof.loc[mask, target_col], df_oof.loc[mask, pred_col],
                           df_oof.loc[mask, lo_col], df_oof.loc[mask, hi_col])
            sub.update({"decile": int(dec)})
            by_decile.append(sub)
    by_class = []
    if "mapbiomas_class" in df_oof.columns:
        classes = pd.to_numeric(df_oof["mapbiomas_class"], errors="coerce")
        for value in sorted(classes.dropna().unique()):
            mask = (classes == value).to_numpy()
            sub = _metrics(df_oof.loc[mask, target_col], df_oof.loc[mask, pred_col],
                           df_oof.loc[mask, lo_col], df_oof.loc[mask, hi_col])
            sub.update({"mapbiomas_class": int(value)})
            if int(mask.sum()) < 3:
                sub["metrics_status"] = "not_reported_n_lt_3"
            else:
                sub["metrics_status"] = "ok"
            by_class.append(sub)
    by_fold = []
    if "fold" in df_oof.columns:
        for value in sorted(df_oof["fold"].dropna().unique()):
            mask = (df_oof["fold"] == value).to_numpy()
            sub = _metrics(df_oof.loc[mask, target_col], df_oof.loc[mask, pred_col],
                           df_oof.loc[mask, lo_col], df_oof.loc[mask, hi_col])
            sub.update({"fold": int(value)})
            by_fold.append(sub)
    return {
        "overall": metrics,
        "by_range": by_range,
        "by_decile": by_decile,
        "by_class": by_class,
        "by_fold": by_fold,
    }


def _evaluate_candidate(
    frame: pd.DataFrame, folds: list[dict[str, Any]], *, target_col: str,
    candidate: str, seed: int, n_estimators: int,
    return_predictions: bool = False,
) -> dict[str, Any]:
    mode_y = "log_target" if candidate == "log_target" else "raw"
    weighting = candidate if candidate in ("high_weight", "high_oversample") else "none"
    calibration = (candidate if candidate.endswith("_calibration") else None)
    oof_pred = np.full(len(frame), np.nan, dtype="float64")
    oof_lo = np.full(len(frame), np.nan, dtype="float64")
    oof_hi = np.full(len(frame), np.nan, dtype="float64")
    oof_fold = np.full(len(frame), -1, dtype="int64")
    fold_diag = []
    for fi, fold in enumerate(folds):
        train_idx = np.asarray(fold["train_idx"])
        test_idx = np.asarray(fold["test_idx"])
        if set(train_idx.tolist()) & set(test_idx.tolist()):
            raise AssertionError("vazamento de indices no fold")
        train = frame.loc[train_idx]
        test = frame.loc[test_idx]
        features = select_features(train)
        if not features:
            raise ValueError("nenhuma feature com cobertura minima no treino do fold")
        X_train = train[features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        X_test = test[features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        y_train = pd.to_numeric(train[target_col], errors="coerce").to_numpy(float)
        y_test = pd.to_numeric(test[target_col], errors="coerce").to_numpy(float)
        imputer = SimpleImputer(strategy="median")
        X_train = imputer.fit_transform(X_train)
        X_test = imputer.transform(X_test)
        # intervalo conformal com residuos OOF internos do treino (sem teste)
        inner_kf = KFold(n_splits=2, shuffle=True, random_state=seed + fi)
        inner_abs = []
        for itr, iva in inner_kf.split(X_train):
            pred_va = _fit_predict_base(
                X_train[itr], y_train[itr], X_train[iva], mode_y=mode_y,
                weighting=weighting, seed=seed, n_estimators=n_estimators,
            )
            inner_abs.append(np.abs(y_train[iva] - pred_va))
        q90 = conformal_quantile_finite(np.concatenate(inner_abs), 0.90)
        if calibration is not None:
            pred_test, calib_params = _calibration_fit_predict(
                X_train, y_train, X_test, calibration, mode_y=mode_y,
                weighting=weighting, seed=seed, n_estimators=n_estimators,
            )
        else:
            pred_test = _fit_predict_base(
                X_train, y_train, X_test, mode_y=mode_y, weighting=weighting,
                seed=seed, n_estimators=n_estimators,
            )
            calib_params = None
        oof_pred[test_idx] = pred_test
        oof_lo[test_idx] = pred_test - q90
        oof_hi[test_idx] = pred_test + q90
        oof_fold[test_idx] = fi
        fold_diag.append({
            "fold": fi, "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)), "n_features": len(features),
            "features_basis": "train_only", "q90": float(q90),
            "calibration_params": calib_params,
        })
    out = frame.copy()
    out["pred"] = oof_pred
    out["lo"] = oof_lo
    out["hi"] = oof_hi
    out["fold"] = oof_fold
    breakdown = _metrics_breakdown(out, target_col=target_col)
    breakdown["oof_coverage"] = float(np.isfinite(oof_pred).mean())
    breakdown["folds"] = fold_diag
    breakdown["leakage_checks"] = {
        "train_test_disjoint": True,
        "preprocess_fit_on_train_only": True,
        "calibration_fit_on_inner_train_only": True,
        "test_target_not_used": True,
    }
    if return_predictions:
        breakdown["predictions"] = oof_pred.tolist()
    return breakdown


def _compute_folds(frame: pd.DataFrame, *, fold_scheme: str) -> list[dict[str, Any]]:
    if fold_scheme == "loso":
        return leave_one_source_out_folds(frame, source_col="source")
    folds, _mode = spatial_cv_folds(
        frame, block_size_m=200_000.0, buffer_m=25_000.0, max_folds=5,
    )
    # associa um fold id sequencial aos indices
    out = []
    for i, fold in enumerate(folds):
        out.append({"fold": i, "train_idx": fold["train_idx"],
                    "test_idx": fold["test_idx"]})
    return out


def run_calibration_study(
    csv_path: str | Path,
    *,
    out_json: str | Path | None = None,
    target_col: str = "agb_total_mg_ha",
    seed: int = 42,
    n_estimators: int = 60,
    candidates: tuple[str, ...] = CANDIDATES,
    fold_schemes: tuple[str, ...] = ("spatial", "loso"),
) -> dict[str, Any]:
    frame = pd.read_csv(csv_path).reset_index(drop=True)
    missing = [c for c in (target_col, "lon", "lat") if c not in frame.columns]
    if missing:
        raise KeyError(f"calibration_study sem colunas: {missing}")
    frame = frame[np.isfinite(pd.to_numeric(frame[target_col], errors="coerce"))].reset_index(drop=True)
    results: dict[str, Any] = {}
    for scheme in fold_schemes:
        if scheme == "loso" and "source" not in frame.columns:
            continue
        folds = _compute_folds(frame, fold_scheme=scheme)
        scheme_res = {}
        for candidate in candidates:
            scheme_res[candidate] = _evaluate_candidate(
                frame, folds, target_col=target_col, candidate=candidate,
                seed=seed, n_estimators=n_estimators,
            )
        results[scheme] = {
            "n_folds": len(folds),
            "candidates": scheme_res,
        }
    report = {
        "schema_version": STUDY_SCHEMA_VERSION,
        "csv": str(csv_path),
        "target_col": target_col,
        "seed": int(seed),
        "n": int(len(frame)),
        "n_estimators": int(n_estimators),
        "candidates": list(candidates),
        "fold_schemes": results,
        "limitations": [
            "Validacao independente externa pendente de R-06; resultados sao OOF internos.",
            "Modelo surrogate RandomForest (60 arvores, max_depth=12) identico entre candidatos; nao substitui retreino.",
            "KCalibracao usa OOF interno do treino (KFold 2); nao usa o fold de teste.",
        ],
    }
    if out_json is not None:
        Path(out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(out_json).write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    return report


__all__ = [
    "CANDIDATES",
    "STUDY_SCHEMA_VERSION",
    "run_calibration_study",
    "select_features",
]
