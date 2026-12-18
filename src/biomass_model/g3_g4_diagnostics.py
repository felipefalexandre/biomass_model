"""Diagnosticos G3/G4 read-only sem aceite (D-T58, Passo 36).

Funcoes puras para:
- AOA estratificada (cobertura, erro dentro/fora, flags/motivo);
- IC por faixa de AGB (cobertura/largura, flags; sem propor correcao);
- classes sem suporte / sem observacao em templates (flags/motivo).
Nenhum numero de aceitacao e produzido; D-T17 permanece ativo; G3/G4 parciais.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

AGB_BINS = [0.0, 20.0, 50.0, 100.0, 150.0, float("inf")]
AGB_LABELS = ["<20", "20-50", "50-100", "100-150", ">=150"]
COVERAGE_LOW = 0.85
COVERAGE_HIGH = 0.95


def agb_bin_labels(values) -> np.ndarray:
    arr = pd.to_numeric(pd.Series(np.asarray(values).ravel()), errors="coerce")
    return pd.cut(
        arr, bins=AGB_BINS, labels=AGB_LABELS, include_lowest=True, right=False,
    ).astype(str).to_numpy()


def aoa_rows(
    distances,
    inside,
    errors,
    groups,
    *,
    min_coverage: float = 0.5,
    error_ratio_flag: float = 1.1,
) -> list[dict[str, Any]]:
    """Linhas de AOA por grupo com cobertura/erro dentro-fora e flags."""
    dist = np.asarray(distances, dtype="float64").ravel()
    flag = np.asarray(inside, dtype=bool).ravel()
    err = np.abs(np.asarray(errors, dtype="float64").ravel())
    grp = np.asarray(groups).ravel()
    if not (len(dist) == len(flag) == len(err) == len(grp)):
        raise ValueError("distances/inside/errors/groups com tamanhos diferentes")
    rows: list[dict[str, Any]] = []
    for value in sorted(set(str(v) for v in grp)):
        mask = np.array([str(v) == value for v in grp])
        if not mask.any():
            continue
        coverage = float(flag[mask].mean())
        err_in = err[mask & flag]
        err_out = err[mask & (~flag)]
        e_in = float(np.nanmean(err_in)) if np.isfinite(err_in).any() else None
        e_out = float(np.nanmean(err_out)) if np.isfinite(err_out).any() else None
        ratio = (e_out / e_in) if (e_in not in (None, 0) and e_out is not None) else None
        flags: list[str] = []
        reasons: list[str] = []
        if coverage < float(min_coverage):
            flags.append("aoa_extrapolacao")
            reasons.append(
                f"cobertura AOA {coverage:.3f} < {float(min_coverage):.2f} "
                f"({int((~flag[mask]).sum())} de {int(mask.sum())} fora)"
            )
        if ratio is not None and ratio > float(error_ratio_flag):
            flags.append("erro_fora_maior")
            reasons.append(f"erro medio fora/dentro={ratio:.3f} > {error_ratio_flag}")
        rows.append({
            "group": value,
            "n": int(mask.sum()),
            "coverage_fraction": coverage,
            "n_inside": int(flag[mask].sum()),
            "n_outside": int((~flag[mask]).sum()),
            "distance_mean_inside": (
                float(np.nanmean(dist[mask & flag])) if flag[mask].any() else None
            ),
            "distance_mean_outside": (
                float(np.nanmean(dist[mask & (~flag)])) if (~flag[mask]).any() else None
            ),
            "error_inside_mean_abs": e_in,
            "error_outside_mean_abs": e_out,
            "error_ratio_outside_inside": ratio,
            "flags": flags,
            "flag": flags[0] if flags else "ok",
            "reason": "; ".join(reasons) if reasons else None,
        })
    return rows


def ic_by_agb_bin(
    target,
    lo,
    hi,
    *,
    method: str = "cv_plus",
    coverage_low: float = COVERAGE_LOW,
    coverage_high: float = COVERAGE_HIGH,
) -> list[dict[str, Any]]:
    """Cobertura/largura IC por faixa de AGB; sem propor correcao."""
    y = np.asarray(target, dtype="float64").ravel()
    lower = np.asarray(lo, dtype="float64").ravel()
    upper = np.asarray(hi, dtype="float64").ravel()
    labels = agb_bin_labels(y)
    valid = np.isfinite(y) & np.isfinite(lower) & np.isfinite(upper)
    inside = (y >= lower) & (y <= upper)
    rows: list[dict[str, Any]] = []
    for label in AGB_LABELS:
        mask = valid & (labels == label)
        if not mask.any():
            continue
        cov = float(inside[mask].mean())
        width = float(np.mean((upper - lower)[mask]))
        flags: list[str] = []
        reasons: list[str] = []
        if cov < coverage_low or cov > coverage_high:
            flags.append("cobertura_fora_85_95")
            reasons.append(
                f"cobertura {cov:.3f} fora de [{coverage_low:.2f}, {coverage_high:.2f}]"
            )
        rows.append({
            "agb_range_mg_ha": label,
            "method": method,
            "n": int(mask.sum()),
            "coverage": cov,
            "width_mean": width,
            "mean_abs_error": float(np.abs(y[mask] - (lower[mask] + upper[mask]) / 2.0).mean()),
            "flags": flags,
            "flag": flags[0] if flags else "ok",
            "reason": "; ".join(reasons) if reasons else None,
        })
    return rows


def unsupported_class_rows(
    entries: list[dict[str, Any]],
    *,
    template: str,
    observed_training_classes: set[int],
) -> list[dict[str, Any]]:
    """Linhas de classes sem suporte/sem observacao com flag e motivo."""
    rows: list[dict[str, Any]] = []
    for entry in entries:
        code = int(entry.get("code"))
        area = float(entry.get("area_ha") or 0.0)
        observed = code in set(int(c) for c in observed_training_classes)
        flags: list[str] = []
        reasons: list[str] = []
        if area > 0:
            flags.append("sem_calculo_sem_suporte")
            reasons.append(
                f"classe {code} sem suporte no contrato (R-11): "
                f"{area:.2f} ha sem calculo"
            )
        else:
            flags.append("sem_area_no_template")
            reasons.append(f"classe {code} sem area neste template ({template})")
        if not observed:
            reasons.append(f"classe {code} sem observacao no treino")
        rows.append({
            "template": template,
            "code": code,
            "label": entry.get("label"),
            "status": entry.get("status"),
            "area_ha": area,
            "observed_in_training": observed,
            "flags": flags,
            "flag": flags[0],
            "reason": "; ".join(reasons),
        })
    return rows


__all__ = [
    "AGB_BINS",
    "AGB_LABELS",
    "COVERAGE_LOW",
    "COVERAGE_HIGH",
    "agb_bin_labels",
    "aoa_rows",
    "ic_by_agb_bin",
    "unsupported_class_rows",
]
