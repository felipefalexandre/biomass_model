"""Rascunho G2 (R-06/R-07): checklist, hashes, metricas OOF estratificadas.

O modulo nao declara G2 fechado nem promove modelo. Ele organiza evidencia:
hashes SHA-256 dos artefatos locais das fontes, metricas por estrato
(fonte/bioma/regiao/classe/faixa) com n explicito e cobertura OOF, e um
relatorio de rascunho que sempre explicita ``g2_closed=False``.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

G2_DRAFT_SCHEMA_VERSION = "g2_draft_v1"
DEFAULT_STRATA = ("source", "biome", "region", "mapbiomas_class")
DEFAULT_AGB_EDGES = (0.0, 50.0, 100.0, 150.0, 300.0, float("inf"))


def _sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_hashes(mapping: dict[str, Iterable[str | Path]]) -> dict[str, list[dict[str, Any]]]:
    """SHA-256 e tamanho de cada artefato por fonte (fail-closed se ausente)."""
    out: dict[str, list[dict[str, Any]]] = {}
    for source, paths in mapping.items():
        rows = []
        for path in paths:
            p = Path(path)
            if not p.exists():
                raise FileNotFoundError(f"artefato ausente para {source}: {p}")
            rows.append({
                "path": str(p),
                "bytes": int(p.stat().st_size),
                "sha256": _sha256_file(p),
            })
        out[str(source)] = rows
    return out


def oof_metrics(y_true, y_pred) -> dict[str, Any]:
    """Metricas OOF com n explicito (RMSE/MAE/vies/R2/slope/sd_ratio/r)."""
    y = np.asarray(y_true, dtype="float64")
    p = np.asarray(y_pred, dtype="float64")
    mask = np.isfinite(y) & np.isfinite(p)
    y, p = y[mask], p[mask]
    n = int(len(y))
    if n == 0:
        return {
            "n": 0, "r2": None, "rmse": None, "mae": None, "bias": None,
            "slope": None, "sd_ratio": None, "r": None,
            "mean_observed": None, "mean_predicted": None,
        }
    residual = p - y
    ss_res = float((residual ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    slope = intercept = None
    if n >= 2 and float(np.ptp(y)) > 0:
        slope, intercept = np.polyfit(y, p, 1)
    sd_obs = float(np.std(y))
    sd_pred = float(np.std(p))
    r = None
    if n >= 2 and sd_obs > 0 and sd_pred > 0:
        r = float(np.corrcoef(y, p)[0, 1])
    return {
        "n": n,
        "r2": (1.0 - ss_res / ss_tot) if ss_tot > 0 else None,
        "rmse": float(np.sqrt((residual ** 2).mean())),
        "mae": float(np.abs(residual).mean()),
        "bias": float(residual.mean()),
        "slope": float(slope) if slope is not None else None,
        "intercept": float(intercept) if intercept is not None else None,
        "sd_ratio": (sd_pred / sd_obs) if sd_obs > 0 else None,
        "r": r,
        "mean_observed": float(y.mean()),
        "mean_predicted": float(p.mean()),
    }


def _metric_fields(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "r2": metrics.get("r2"),
        "rmse": metrics.get("rmse"),
        "mae": metrics.get("mae"),
        "bias": metrics.get("bias"),
        "slope": metrics.get("slope"),
        "sd_ratio": metrics.get("sd_ratio"),
        "r": metrics.get("r"),
    }


def stratified_metrics(
    frame: pd.DataFrame,
    *,
    target_col: str = "observed",
    pred_col: str = "predicted",
    strata: Iterable[str] = DEFAULT_STRATA,
    agb_edges: Iterable[float] = DEFAULT_AGB_EDGES,
    min_n: int = 3,
) -> dict[str, Any]:
    """Metricas por estrato e faixa de AGB; n<min_n sai como nao reportado."""
    if target_col not in frame.columns or pred_col not in frame.columns:
        raise KeyError(f"colunas ausentes para metricas: {target_col!r}/{pred_col!r}")
    overall = oof_metrics(frame[target_col], frame[pred_col])
    by_stratum: dict[str, dict[str, Any]] = {}
    for col in strata:
        if col not in frame.columns:
            continue
        groups: dict[str, Any] = {}
        values = frame[col]
        keys = values.dropna().astype(str).unique().tolist()
        for key in sorted(keys):
            subset = frame[values.astype(str) == key]
            metrics = oof_metrics(subset[target_col], subset[pred_col])
            n = int(len(subset))
            entry: dict[str, Any] = {"n": n}
            if n >= int(min_n):
                entry["status"] = "ok"
                entry.update(_metric_fields(metrics))
                entry.update({
                    "mean_observed": metrics.get("mean_observed"),
                    "mean_predicted": metrics.get("mean_predicted"),
                })
            else:
                entry["status"] = "not_reported_n_lt_3"
                entry.update({k: None for k in _metric_fields(metrics)})
            groups[key] = entry
        by_stratum[col] = groups
    edges = [float(e) for e in agb_edges]
    y = pd.to_numeric(frame[target_col], errors="coerce").to_numpy(dtype="float64")
    by_range: list[dict[str, Any]] = []
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (y >= low) & (y < high if np.isfinite(high) else y <= high)
        subset = frame.loc[mask]
        n = int(len(subset))
        if n == 0:
            continue
        label = (f"{low:g}-{high:g}" if np.isfinite(high) else f">={low:g}")
        metrics = oof_metrics(subset[target_col], subset[pred_col])
        entry = {"range": label, "n": n}
        if n >= int(min_n):
            entry["status"] = "ok"
            entry.update(_metric_fields(metrics))
        else:
            entry["status"] = "not_reported_n_lt_3"
            entry.update({k: None for k in _metric_fields(metrics)})
        by_range.append(entry)
    return {
        "overall": overall,
        "by_stratum": by_stratum,
        "by_range": by_range,
        "min_n": int(min_n),
        "agb_edges": edges,
    }


def ceos_coverage_summary(screened: pd.DataFrame) -> dict[str, Any]:
    """Cobertura CEOS por fonte: niveis e criterios falhos (n explicito)."""
    criteria = [
        "criterion_metadata", "criterion_allometry", "criterion_definition",
        "criterion_area", "criterion_coords", "criterion_temporal",
        "project_criterion_independent", "project_criterion_buffer",
    ]
    criteria = [c for c in criteria if c in screened.columns]

    def _summarize(frame: pd.DataFrame) -> dict[str, Any]:
        def _failed(sub: pd.DataFrame) -> dict[str, int]:
            out: dict[str, int] = {}
            for col in criteria:
                values = sub[col].fillna(False).astype(bool)
                out[col] = int((~values).sum())
            return out

        levels = (
            frame["ceos_level"].value_counts().to_dict()
            if "ceos_level" in frame.columns else {}
        )
        fail_dist = (
            frame["n_fail"].value_counts().sort_index()
            .astype(int).to_dict()
            if "n_fail" in frame.columns else {}
        )
        return {
            "n": int(len(frame)),
            "by_level": {str(k): int(v) for k, v in levels.items()},
            "n_fail_distribution": {str(k): int(v) for k, v in fail_dist.items()},
            "failed_criteria": _failed(frame),
        }

    out = _summarize(screened)
    by_source: dict[str, Any] = {}
    if "source" in screened.columns:
        for source in sorted(screened["source"].dropna().astype(str).unique()):
            subset = screened[screened["source"].astype(str) == source]
            by_source[source] = _summarize(subset)
    out["by_source"] = by_source
    out["criteria_checked"] = criteria
    return out


def build_g2_draft(
    *,
    source_checklist: dict[str, Any],
    artifact_hashes: dict[str, Any],
    loso_primary: dict[str, Any],
    loso_all: dict[str, Any],
    stratification_primary: dict[str, Any],
    ceos_check: dict[str, Any],
    sources_processed: list[str],
    blocks: list[dict[str, Any]],
    notes: list[str],
) -> dict[str, Any]:
    """Monta o rascunho G2 explicito (nunca promove; registry intacto)."""
    return {
        "schema_version": G2_DRAFT_SCHEMA_VERSION,
        "status": "draft",
        "g2_closed": False,
        "promotion_eligible": False,
        "champion": False,
        "registry_changed": False,
        "flags": ["nao_fecha_g2", "rascunho_nao_validacao_oficial", "sem_promocao"],
        "sources_processed": list(sources_processed),
        "n_sources_processed": int(len(sources_processed)),
        "source_checklist": source_checklist,
        "artifact_hashes": artifact_hashes,
        "loso": {
            "primary_kept": loso_primary,
            "all": loso_all,
        },
        "stratification_primary_kept": stratification_primary,
        "ceos_check": ceos_check,
        "blocks": list(blocks),
        "notes": list(notes),
    }


__all__ = [
    "G2_DRAFT_SCHEMA_VERSION",
    "artifact_hashes",
    "ceos_coverage_summary",
    "oof_metrics",
    "stratified_metrics",
    "build_g2_draft",
]
