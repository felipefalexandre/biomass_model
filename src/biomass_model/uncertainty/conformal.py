"""Intervalos conformais para modelos de campo com validação por folds espaciais.

O modo `cross_conformal` usa, para cada fold, os resíduos absolutos dos outros folds como
conjunto de calibração. É uma aproximação honesta para OOF espacial; não substitui a propagação
de erro de referência, alometria e amostragem.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def conformal_quantile(residuals: np.ndarray, coverage: float = 0.90) -> float:
    values = np.abs(np.asarray(residuals, dtype="float64"))
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return float("nan")
    return float(np.quantile(values, coverage))


def cross_conformal(
    predictions: pd.DataFrame,
    *,
    target_col: str = "agb_mg_ha",
    pred_col: str = "pred",
    fold_col: str = "fold",
    coverage: float = 0.90,
    group_cols: tuple[str, ...] = ("fitofisionomia_group", "biome", "source"),
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Adiciona lo/hi por fold e calcula cobertura e largura empíricas."""
    df = predictions.copy()
    if fold_col not in df.columns:
        raise KeyError(f"coluna de fold {fold_col!r} ausente")
    if pred_col not in df.columns or target_col not in df.columns:
        raise KeyError("predições precisam de pred e alvo")
    df["residual"] = df[pred_col] - df[target_col]
    df["lo"] = np.nan
    df["hi"] = np.nan
    df["conformal_q"] = np.nan

    by_fold = []
    for fold in sorted(df[fold_col].dropna().unique()):
        test = df[fold_col] == fold
        calib = ~test
        q = conformal_quantile(df.loc[calib, "residual"].to_numpy(), coverage)
        df.loc[test, "lo"] = df.loc[test, pred_col] - q
        df.loc[test, "hi"] = df.loc[test, pred_col] + q
        df.loc[test, "conformal_q"] = q
        y = df.loc[test, target_col].to_numpy(dtype="float64")
        lo = df.loc[test, "lo"].to_numpy(dtype="float64")
        hi = df.loc[test, "hi"].to_numpy(dtype="float64")
        inside = (y >= lo) & (y <= hi)
        by_fold.append({
            "fold": int(fold),
            "n": int(test.sum()),
            "q": q,
            "coverage": float(np.mean(inside)) if len(inside) else None,
            "width": float(np.mean(hi - lo)) if len(hi) else None,
        })

    y = df[target_col].to_numpy(dtype="float64")
    lo = df["lo"].to_numpy(dtype="float64")
    hi = df["hi"].to_numpy(dtype="float64")
    valid = np.isfinite(y) & np.isfinite(lo) & np.isfinite(hi)
    inside = (y >= lo) & (y <= hi)
    overall = {
        "coverage_nominal": coverage,
        "coverage": float(inside[valid].mean()) if valid.any() else None,
        "width": float(np.mean((hi - lo)[valid])) if valid.any() else None,
        "n": int(valid.sum()),
    }
    by_group = []
    for col in group_cols:
        if col not in df.columns:
            continue
        for value in sorted(df[col].dropna().astype(str).unique()):
            mask = valid & (df[col].astype(str) == value).to_numpy()
            if mask.sum() < 3:
                continue
            by_group.append({
                col: value,
                "n": int(mask.sum()),
                "coverage": float(inside[mask].mean()),
                "width": float(np.mean((hi - lo)[mask])),
            })
    summary = {
        "overall": overall,
        "by_fold": by_fold,
        "by_group": by_group,
        "note": "Cobertura empírica dos resíduos OOF; não inclui erro de referência/alometria.",
    }
    return df, summary


def conformal_quantile_finite(
    residuals: np.ndarray, coverage: float = 0.90,
) -> float:
    """Quantil conformal com correção de amostra finita ceil((n+1)*coverage)."""
    values = np.abs(np.asarray(residuals, dtype="float64"))
    values = values[np.isfinite(values)]
    n = len(values)
    if n == 0:
        return float("nan")
    k = int(np.ceil((n + 1) * float(coverage)))
    k = min(max(k, 1), n)
    return float(np.partition(values, k - 1)[k - 1])


def _interval_summary(
    df: pd.DataFrame,
    *, target_col: str, coverage: float, method: str,
    group_cols: tuple[str, ...],
) -> dict[str, Any]:
    y = df[target_col].to_numpy(dtype="float64")
    lo = df["lo"].to_numpy(dtype="float64")
    hi = df["hi"].to_numpy(dtype="float64")
    valid = np.isfinite(y) & np.isfinite(lo) & np.isfinite(hi)
    inside = (y >= lo) & (y <= hi)
    overall = {
        "method": method,
        "coverage_nominal": float(coverage),
        "coverage": float(inside[valid].mean()) if valid.any() else None,
        "width": float(np.mean((hi - lo)[valid])) if valid.any() else None,
        "n": int(valid.sum()),
        "unit": "Mg/ha (IC AGB; nao inclui erro de referencia/alometria)",
    }
    by_group = []
    for col in group_cols:
        if col not in df.columns:
            continue
        for value in sorted(df[col].dropna().astype(str).unique()):
            mask = valid & (df[col].astype(str) == value).to_numpy()
            if mask.sum() == 0:
                continue
            by_group.append({
                "group_col": col,
                "group": value,
                "n": int(mask.sum()),
                "coverage": float(inside[mask].mean()),
                "width": float(np.mean((hi - lo)[mask])),
            })
    return {
        "overall": overall,
        "by_group": by_group,
        "note": (
            "IC conformal de AGB (residuos OOF); nao confundir com incerteza de "
            "modelo (entropy/margin) nem com componentes D-T10 de calibracao/"
            "referencia; aceite 85-95% em sitios independentes fica pendente R-06."
        ),
    }


def cv_plus(
    predictions: pd.DataFrame,
    *,
    target_col: str = "agb_mg_ha",
    pred_col: str = "pred",
    fold_col: str = "fold",
    coverage: float = 0.90,
    group_cols: tuple[str, ...] = ("biome", "fitofisionomia_group", "source"),
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """CV+ com quantil conformal de amostra finita por fold (calibra nos outros folds)."""
    df = predictions.copy()
    if fold_col not in df.columns:
        raise KeyError(f"coluna de fold {fold_col!r} ausente")
    df["residual"] = df[pred_col] - df[target_col]
    df["lo"] = np.nan
    df["hi"] = np.nan
    df["conformal_q"] = np.nan
    by_fold = []
    for fold in sorted(df[fold_col].dropna().unique()):
        test = df[fold_col] == fold
        calib = ~test
        q = conformal_quantile_finite(
            df.loc[calib, "residual"].to_numpy(dtype="float64"), coverage,
        )
        df.loc[test, "lo"] = df.loc[test, pred_col] - q
        df.loc[test, "hi"] = df.loc[test, pred_col] + q
        df.loc[test, "conformal_q"] = q
        y = df.loc[test, target_col].to_numpy(dtype="float64")
        lo = df.loc[test, "lo"].to_numpy(dtype="float64")
        hi = df.loc[test, "hi"].to_numpy(dtype="float64")
        inside = (y >= lo) & (y <= hi)
        by_fold.append({
            "fold": int(fold), "n": int(test.sum()), "q": q,
            "coverage": float(inside.mean()) if len(inside) else None,
            "width": float((hi - lo).mean()) if len(hi) else None,
        })
    summary = _interval_summary(
        df, target_col=target_col, coverage=coverage, method="cv_plus",
        group_cols=group_cols,
    )
    summary["by_fold"] = by_fold
    summary["finite_sample"] = True
    return df, summary


def jackknife_plus(
    predictions: pd.DataFrame,
    *,
    target_col: str = "agb_mg_ha",
    pred_col: str = "pred",
    coverage: float = 0.90,
    group_cols: tuple[str, ...] = ("biome", "fitofisionomia_group", "source"),
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Jackknife+ aproximado sobre residuos OOF: quantil deixando a linha i fora."""
    df = predictions.copy()
    df["residual"] = df[pred_col] - df[target_col]
    residuals = df["residual"].to_numpy(dtype="float64")
    lo = np.full(len(df), np.nan, dtype="float64")
    hi = np.full(len(df), np.nan, dtype="float64")
    q_arr = np.full(len(df), np.nan, dtype="float64")
    for i in range(len(df)):
        calib = np.delete(residuals, i)
        q = conformal_quantile_finite(calib, coverage)
        q_arr[i] = q
        pred_i = float(df[pred_col].iloc[i])
        lo[i] = pred_i - q
        hi[i] = pred_i + q
    df["lo"] = lo
    df["hi"] = hi
    df["conformal_q"] = q_arr
    summary = _interval_summary(
        df, target_col=target_col, coverage=coverage, method="jackknife_plus",
        group_cols=group_cols,
    )
    summary["finite_sample"] = True
    return df, summary


def grouped_conformal(
    predictions: pd.DataFrame,
    *,
    target_col: str = "agb_mg_ha",
    pred_col: str = "pred",
    fold_col: str = "fold",
    group_col: str = "biome",
    coverage: float = 0.90,
    min_calibration: int = 5,
    extra_group_cols: tuple[str, ...] = ("fitofisionomia_group", "source"),
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Conformal agrupado por ``group_col`` com calibração por fold/grupo.

    Para cada grupo e fold, calibra nos resíduos dos outros folds do mesmo grupo;
    se o grupo tiver menos de ``min_calibration`` resíduos, usa calibração global
    dos outros folds e registra o fallback no resumo.
    """
    df = predictions.copy()
    if fold_col not in df.columns:
        raise KeyError(f"coluna de fold {fold_col!r} ausente")
    if group_col not in df.columns:
        raise KeyError(f"coluna de grupo {group_col!r} ausente")
    df["residual"] = df[pred_col] - df[target_col]
    df["lo"] = np.nan
    df["hi"] = np.nan
    df["conformal_q"] = np.nan
    df["conformal_group"] = ""
    df["conformal_fallback"] = False
    by_fold_group = []
    for fold in sorted(df[fold_col].dropna().unique()):
        fold_test = df[fold_col] == fold
        for group in sorted(df[group_col].dropna().astype(str).unique()):
            test = fold_test & (df[group_col].astype(str) == group)
            if not test.any():
                continue
            same_group_calib = (~fold_test) & (df[group_col].astype(str) == group)
            fallback = bool(same_group_calib.sum() < int(min_calibration))
            if fallback:
                calib = ~fold_test
            else:
                calib = same_group_calib
            q = conformal_quantile_finite(
                df.loc[calib, "residual"].to_numpy(dtype="float64"), coverage,
            )
            df.loc[test, "lo"] = df.loc[test, pred_col] - q
            df.loc[test, "hi"] = df.loc[test, pred_col] + q
            df.loc[test, "conformal_q"] = q
            df.loc[test, "conformal_group"] = group
            df.loc[test, "conformal_fallback"] = fallback
            y = df.loc[test, target_col].to_numpy(dtype="float64")
            lo = df.loc[test, "lo"].to_numpy(dtype="float64")
            hi = df.loc[test, "hi"].to_numpy(dtype="float64")
            inside = (y >= lo) & (y <= hi)
            by_fold_group.append({
                "fold": int(fold), "group": group, "n": int(test.sum()),
                "q": q, "fallback": fallback,
                "coverage": float(inside.mean()) if len(inside) else None,
                "width": float((hi - lo).mean()) if len(hi) else None,
            })
    summary = _interval_summary(
        df, target_col=target_col, coverage=coverage, method="grouped_conformal",
        group_cols=(group_col, *extra_group_cols),
    )
    summary["by_fold_group"] = by_fold_group
    summary["group_col"] = group_col
    summary["min_calibration"] = int(min_calibration)
    summary["finite_sample"] = True
    return df, summary
