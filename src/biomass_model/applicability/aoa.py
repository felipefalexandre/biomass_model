"""AOA por distância ao treino em features padronizadas (Meyer & Pebesma, 2021)."""

from __future__ import annotations

from typing import Any

import numpy as np


def fit_aoa(X: np.ndarray, *, quantile: float = 0.95) -> dict[str, Any]:
    from sklearn.neighbors import NearestNeighbors

    values = np.asarray(X, dtype="float64")
    mean = np.nanmean(values, axis=0)
    sd = np.nanstd(values, axis=0)
    sd[~np.isfinite(sd) | (sd == 0)] = 1.0
    Z = (values - mean) / sd
    nn = NearestNeighbors(n_neighbors=2).fit(Z)
    distances = nn.kneighbors(Z, return_distance=True)[0][:, 1]
    threshold = float(np.quantile(distances, quantile))
    return {
        "mean": mean,
        "sd": sd,
        "threshold": threshold,
        "quantile": quantile,
        "reference": Z,
        "n_reference": int(len(Z)),
    }


def score_aoa(aoa: dict[str, Any], X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from sklearn.neighbors import NearestNeighbors

    values = np.asarray(X, dtype="float64")
    Z = (values - aoa["mean"]) / aoa["sd"]
    nn = NearestNeighbors(n_neighbors=1).fit(aoa["reference"])
    distances = nn.kneighbors(Z, return_distance=True)[0][:, 0]
    return distances, distances <= float(aoa["threshold"])


def characterize_aoa(
    distances,
    inside,
    *,
    errors=None,
    groups=None,
    threshold: float | None = None,
) -> dict[str, Any]:
    """Caracteriza AOA: cobertura, erro dentro/fora e limitacoes.

    ``errors`` (opcional) e o erro absoluto ou residual de referencia por linha;
    ausentes aparecem como ``None`` (nunca zero). Nao substitui validacao externa.
    """
    dist = np.asarray(distances, dtype="float64").ravel()
    flag = np.asarray(inside, dtype=bool).ravel()
    if len(dist) != len(flag):
        raise ValueError("distances e inside com tamanhos diferentes")
    n = len(flag)
    coverage = float(flag.mean()) if n else None
    out: dict[str, Any] = {
        "n": int(n),
        "threshold": (float(threshold) if threshold is not None else None),
        "coverage_fraction": coverage,
        "n_inside": int(flag.sum()),
        "n_outside": int((~flag).sum()),
        "distance_mean_inside": (float(np.nanmean(dist[flag])) if flag.any() else None),
        "distance_mean_outside": (float(np.nanmean(dist[~flag])) if (~flag).any() else None),
        "error_inside_mean_abs": None,
        "error_outside_mean_abs": None,
        "error_ratio_outside_inside": None,
        "by_group": [],
        "limitations": [
            "AOA mede extrapolacao no espaco de features; nao garante acuracia "
            "nem substitui validacao independente (R-06).",
            "Erro dentro/fora usa o erro fornecido (ex.: |pred-obs|); se ausente, "
            "fica None e nao zero.",
            "Cobertura 85-95% de IC em sitios independentes permanece pendente de R-06.",
        ],
    }
    if errors is not None:
        err = np.abs(np.asarray(errors, dtype="float64").ravel())
        if len(err) != n:
            raise ValueError("errors com tamanho diferente de distances")
        valid_in = flag & np.isfinite(err)
        valid_out = (~flag) & np.isfinite(err)
        if valid_in.any():
            out["error_inside_mean_abs"] = float(err[valid_in].mean())
        if valid_out.any():
            out["error_outside_mean_abs"] = float(err[valid_out].mean())
        if (out["error_inside_mean_abs"] is not None
                and out["error_outside_mean_abs"] is not None
                and out["error_inside_mean_abs"] > 0):
            out["error_ratio_outside_inside"] = float(
                out["error_outside_mean_abs"] / out["error_inside_mean_abs"]
            )
    if groups is not None:
        group_arr = np.asarray(groups).ravel()
        if len(group_arr) != n:
            raise ValueError("groups com tamanho diferente de distances")
        for value in sorted(set(str(v) for v in group_arr)):
            mask = np.array([str(v) == value for v in group_arr])
            entry = {
                "group": value,
                "n": int(mask.sum()),
                "coverage_fraction": float(flag[mask].mean()) if mask.any() else None,
                "n_inside": int(flag[mask].sum()),
                "n_outside": int((~flag[mask]).sum()),
                "error_inside_mean_abs": None,
                "error_outside_mean_abs": None,
            }
            if errors is not None:
                err_g = np.abs(np.asarray(errors, dtype="float64").ravel())[mask]
                in_g = mask & flag
                out_g = mask & (~flag)
                if in_g.any() and np.isfinite(err_g[flag[mask]]).any():
                    entry["error_inside_mean_abs"] = float(
                        np.nanmean(np.abs(np.asarray(errors, dtype="float64").ravel())[in_g])
                    )
                if out_g.any() and np.isfinite(err_g[~flag[mask]]).any():
                    entry["error_outside_mean_abs"] = float(
                        np.nanmean(np.abs(np.asarray(errors, dtype="float64").ravel())[out_g])
                    )
            out["by_group"].append(entry)
    return out
