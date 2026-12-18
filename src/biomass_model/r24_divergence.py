"""Divergencia R-24: IBGE x substituto MapBiomas x classes MapBiomas (D-T57).

Le rasters/artefatos existentes read-only e compara, nas mesmas celulas
elegiveis (AGB finito + domain_mask=1 + classes validas), a distribuicao
por fitofisionomia IBGE oficial (D-T24), pelo substituto nomeado
``mapbiomas_groups_temporary_v1`` (crosswalk vegetation_mask.class_group) e
por classe MapBiomas. A divergencia e a distancia de variacao total (TV) das
fracoes de area/estoque; ``divergence_high`` se TV >= limiar registrado 0,10.
Nao e validacao de acuracia; IBGE 1:250k e mais grosseira que o mapa 30 m;
IBGE nao e preditor (D-T26); nao fecha R-24 por decreto.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

DIVERGENCE_HIGH_THRESHOLD = 0.10

_IBGE_COARSE_MAP = {
    "forest": "forest",
    "anthropogenic": "pasture",
    "secondary": "secondary",
}


def _coarse_ibge(group: str) -> str:
    text = str(group or "").strip().lower()
    return _IBGE_COARSE_MAP.get(text, text or "unknown")


def _table_summary(
    labels: np.ndarray,
    agb: np.ndarray,
    area: np.ndarray,
    extra: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], float, float]:
    frame = pd.DataFrame({
        "label": labels.astype(str),
        "agb": agb.astype(float),
        "area": area.astype(float),
    })
    total_area = float(frame["area"].sum())
    total_stock = float((frame["agb"] * frame["area"]).sum())
    rows = []
    for label in sorted(frame["label"].unique()):
        sub = frame[frame["label"] == label]
        area_ha = float(sub["area"].sum())
        stock = float((sub["agb"] * sub["area"]).sum())
        rows.append({
            "label": label,
            "n_cells": int(len(sub)),
            "area_ha": area_ha,
            "area_fraction": (area_ha / total_area) if total_area > 0 else None,
            "mean_agbd_mg_ha": float(sub["agb"].mean()),
            "total_mg": stock,
            "stock_fraction": (stock / total_stock) if total_stock > 0 else None,
            **(extra or {}),
        })
    return rows, total_area, total_stock


def _tv_distance(rows_a: list[dict], rows_b: list[dict], *, field: str) -> float:
    frac_a = {str(r["label"]): float(r.get(field) or 0.0) for r in rows_a}
    frac_b = {str(r["label"]): float(r.get(field) or 0.0) for r in rows_b}
    keys = sorted(set(frac_a) | set(frac_b))
    return float(0.5 * sum(abs(frac_a.get(k, 0.0) - frac_b.get(k, 0.0))
                           for k in keys))


def compute_divergence_from_arrays(
    *,
    agb_mg_ha: np.ndarray,
    ibge_codes: np.ndarray,
    mapbiomas_codes: np.ndarray,
    area_per_cell_ha: float,
    ibge_labels: dict[int, str],
    ibge_groups: dict[int, str],
    mapbiomas_class_group: dict[int, str],
    eligible_mask: np.ndarray | None = None,
    threshold: float = DIVERGENCE_HIGH_THRESHOLD,
    template_label: str = "template",
) -> dict[str, Any]:
    """Calcula tabelas por categoria e TV de area/estoque em celulas elegiveis."""
    agb = np.asarray(agb_mg_ha, dtype="float64").ravel()
    ibge = np.asarray(ibge_codes, dtype="int64").ravel()
    mb = np.asarray(mapbiomas_codes, dtype="int64").ravel()
    if not (len(agb) == len(ibge) == len(mb)):
        raise ValueError("agb/ibge/mapbiomas com tamanhos diferentes")
    eligible = np.isfinite(agb) & (ibge > 0) & (mb > 0)
    if eligible_mask is not None:
        eligible &= np.asarray(eligible_mask, dtype=bool).ravel()
    if not eligible.any():
        return {
            "template": template_label,
            "n_eligible_cells": 0,
            "area_ha": 0.0,
            "threshold": float(threshold),
            "divergence_high": False,
            "error": "sem celulas elegiveis",
        }
    agb_e = agb[eligible]
    ibge_e = ibge[eligible]
    mb_e = mb[eligible]
    area_e = np.full(len(agb_e), float(area_per_cell_ha), dtype="float64")

    ibge_detail_labels = np.array([
        f"{int(c)}:{ibge_labels.get(int(c), 'unknown')}" for c in ibge_e
    ])
    ibge_coarse_labels = np.array([
        _coarse_ibge(ibge_groups.get(int(c), "unknown")) for c in ibge_e
    ])
    sub_labels = np.array([
        str(mapbiomas_class_group.get(int(c), "unknown")) for c in mb_e
    ])
    mb_class_labels = np.array([str(int(c)) for c in mb_e])

    ibge_rows, total_area, total_stock = _table_summary(
        ibge_detail_labels, agb_e, area_e,
    )
    ibge_coarse_rows, _, _ = _table_summary(
        ibge_coarse_labels, agb_e, area_e,
    )
    sub_rows, _, _ = _table_summary(sub_labels, agb_e, area_e)
    mb_rows, _, _ = _table_summary(mb_class_labels, agb_e, area_e)
    area_tv = _tv_distance(ibge_coarse_rows, sub_rows, field="area_fraction")
    stock_tv = _tv_distance(ibge_coarse_rows, sub_rows, field="stock_fraction")
    max_area_diff = 0.0
    coarse_a = {r["label"]: float(r["area_fraction"] or 0.0)
                for r in ibge_coarse_rows}
    coarse_b = {r["label"]: float(r["area_fraction"] or 0.0)
                for r in sub_rows}
    for key in set(coarse_a) | set(coarse_b):
        max_area_diff = max(
            max_area_diff, abs(coarse_a.get(key, 0.0) - coarse_b.get(key, 0.0))
        )
    high = bool(max(area_tv, stock_tv) >= float(threshold))
    return {
        "template": template_label,
        "n_eligible_cells": int(eligible.sum()),
        "area_ha": total_area,
        "total_mg": total_stock,
        "area_per_cell_ha": float(area_per_cell_ha),
        "threshold": float(threshold),
        "by_fitofisionomia_ibge": ibge_rows,
        "by_fitofisionomia_ibge_coarse": ibge_coarse_rows,
        "by_substitute_mapbiomas_groups": sub_rows,
        "by_mapbiomas_class": mb_rows,
        "divergence": {
            "metric": "total_variation_distance (0.5*sum|p_ibge - p_sub|)",
            "area_tv_distance": area_tv,
            "stock_tv_distance": stock_tv,
            "max_abs_area_fraction_diff": max_area_diff,
            "threshold": float(threshold),
            "divergence_high": high,
            "flag": "divergence_high" if high else "divergence_low",
            "reason": (
                f"TV area={area_tv:.3f}, TV estoque={stock_tv:.3f} vs limiar "
                f"{threshold:.2f} (IBGE oficial x substituto mapbiomas_groups_temporary)"
            ),
        },
    }


__all__ = [
    "DIVERGENCE_HIGH_THRESHOLD",
    "compute_divergence_from_arrays",
]
