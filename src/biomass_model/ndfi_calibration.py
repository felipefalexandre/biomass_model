"""Calibracao do limiar de NDFI para mascarar degradacao.

Dado um vetor de NDFI e rotulos binarios (True = degradado), avalia limiares e escolhe o que
maximiza a acuracia balanceada (media de recall do degradado e especificidade do intacto).
A regra da mascara e: ``degradado = NDFI < limiar``.
"""

from __future__ import annotations

import numpy as np


def threshold_metrics(ndfi, labels, threshold: float) -> dict[str, float]:
    nd = np.asarray(ndfi, dtype="float64")
    y = np.asarray(labels).astype(bool)
    mask = np.isfinite(nd)
    nd, y = nd[mask], y[mask]
    pred = nd < float(threshold)
    tp = int(np.sum(pred & y))
    fp = int(np.sum(pred & ~y))
    tn = int(np.sum(~pred & ~y))
    fn = int(np.sum(~pred & y))
    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    specificity = tn / (tn + fp) if (tn + fp) else float("nan")
    balanced = float(np.nanmean([recall, specificity]))
    return {
        "threshold": float(threshold), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "recall_degraded": float(recall), "specificity_intact": float(specificity),
        "balanced_accuracy": balanced,
    }


def best_threshold(ndfi, labels, *, grid: np.ndarray | None = None):
    """Retorna (melhor, todos_os_resultados). Melhor = maior acuracia balanceada."""
    nd = np.asarray(ndfi, dtype="float64")
    finite = nd[np.isfinite(nd)]
    if finite.size == 0:
        raise ValueError("sem NDFI valido")
    if grid is None:
        grid = np.linspace(float(np.min(finite)), float(np.max(finite)), 101)
    results = [threshold_metrics(nd, labels, t) for t in grid]
    best = max(results, key=lambda r: r["balanced_accuracy"]
               if np.isfinite(r["balanced_accuracy"]) else -1.0)
    return best, results
