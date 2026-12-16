"""Avaliacao leave-one-source-out (R-07/R-06) com pre-processamento por fold.

Cada fold deixa uma fonte inteira fora do treino. ``preprocess_fn`` recebe
``(train_df, test_df)`` e deve ajustar qualquer transformacao apenas no treino;
o modelo tambem e ajustado apenas no treino do fold. O relatorio traz metricas
por fonte/fold, n e cobertura OOF; a checagem de vazamento falha alto se a
fonte held-out aparecer no treino.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd

from .spatial import leave_one_source_out_folds


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    y = np.asarray(y_true, dtype="float64")
    p = np.asarray(y_pred, dtype="float64")
    mask = np.isfinite(y) & np.isfinite(p)
    y, p = y[mask], p[mask]
    if not len(y):
        return {"n": 0, "r2": None, "rmse": None, "mae": None, "bias": None}
    residual = p - y
    ss_res = float((residual ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {
        "n": int(len(y)),
        "r2": (1.0 - ss_res / ss_tot if ss_tot > 0 else None),
        "rmse": float(np.sqrt((residual ** 2).mean())),
        "mae": float(np.abs(residual).mean()),
        "bias": float(residual.mean()),
    }


def evaluate_leave_one_source_out(
    frame: pd.DataFrame,
    *,
    source_col: str,
    target_col: str,
    feature_cols: list[str],
    model_factory: Callable[[], Any],
    preprocess_fn: Callable[[pd.DataFrame, pd.DataFrame], tuple[pd.DataFrame, pd.DataFrame]] | None = None,
    min_test: int = 1,
    min_train: int = 1,
    return_oof: bool = False,
) -> dict[str, Any]:
    """Executa LOSO e devolve relatorio por fonte/fold + cobertura OOF.

    Com ``return_oof=True`` inclui ``oof_rows`` (``index``, ``source``,
    ``observed``, ``predicted``) para estratificacao posterior sem ajustar nada
    no fold de teste.
    """
    if source_col not in frame.columns:
        raise KeyError(f"coluna de fonte ausente: {source_col}")
    missing_features = [c for c in [*feature_cols, target_col] if c not in frame.columns]
    if missing_features:
        raise KeyError(f"colunas ausentes para LOSO: {missing_features}")
    folds = leave_one_source_out_folds(
        frame, source_col=source_col, min_test=min_test, min_train=min_train,
    )
    oof = pd.Series(np.nan, index=frame.index, dtype="float64")
    fold_rows: list[dict[str, Any]] = []
    for fold in folds:
        train = frame.loc[fold["train_idx"]].copy()
        test = frame.loc[fold["test_idx"]].copy()
        train_sources = set(train[source_col].astype(str))
        test_sources = set(test[source_col].astype(str))
        if train_sources & test_sources:
            raise AssertionError(
                f"vazamento de fonte no fold {fold['held_out_source']}: "
                f"{train_sources & test_sources}"
            )
        if preprocess_fn is not None:
            train, test = preprocess_fn(train, test)
        model = model_factory()
        model.fit(
            train[feature_cols].to_numpy(dtype="float64"),
            train[target_col].to_numpy(dtype="float64"),
        )
        pred = np.asarray(
            model.predict(test[feature_cols].to_numpy(dtype="float64")),
            dtype="float64",
        )
        oof.loc[test.index] = pred
        metrics = _metrics(test[target_col].to_numpy(dtype="float64"), pred)
        fold_rows.append({
            "fold": int(fold["fold"]),
            "held_out_source": fold["held_out_source"],
            "train_sources": sorted(train_sources),
            "test_sources": sorted(test_sources),
            "n_train": int(len(train)),
            "n_test": int(len(test)),
            **metrics,
        })
    valid = np.isfinite(oof.to_numpy(dtype="float64"))
    overall = _metrics(
        frame.loc[valid, target_col].to_numpy(dtype="float64"),
        oof.loc[valid].to_numpy(dtype="float64"),
    )
    by_source = {
        row["held_out_source"]: {
            "n_test": row["n_test"], "r2": row["r2"], "rmse": row["rmse"],
            "mae": row["mae"], "bias": row["bias"],
        }
        for row in fold_rows
    }
    report: dict[str, Any] = {
        "schema_version": "loso_eval_v1",
        "source_col": source_col,
        "target_col": target_col,
        "feature_cols": list(feature_cols),
        "n": int(len(frame)),
        "n_oof": int(valid.sum()),
        "oof_coverage": float(valid.mean()) if len(frame) else 0.0,
        "overall": overall,
        "folds": fold_rows,
        "by_source": by_source,
        "leakage_checks": {
            "sources_disjoint": True,
            "preprocess_fit_on_train_only": preprocess_fn is not None,
        },
    }
    if return_oof:
        oof_rows = []
        for idx in frame.index:
            pred_value = oof.loc[idx]
            pred = float(pred_value) if np.isfinite(pred_value) else None
            observed = frame.at[idx, target_col]
            oof_rows.append({
                "index": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
                "source": str(frame.at[idx, source_col]),
                "observed": float(observed) if np.isfinite(observed) else None,
                "predicted": pred,
            })
        report["oof_rows"] = oof_rows
    return report


__all__ = ["evaluate_leave_one_source_out"]
