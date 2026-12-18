"""Sensibilidade alometrica em amostras de campo (R-16 / D-T56, Passo 34).

Executa somente equacoes vetadas/executaveis com os inputs existentes
(dominio de DAP declarado; protocolo valida status/unidade; equacoes
pendentes/catalogo bloqueadas). Compara a AGB primaria (Chave 2005 moist para
arvores + equacao ORNL para palmeiras/lianas quando identificadas) com a
alternativa "todas em Chave 2005 moist" por equacao/parcela/faixa de DAP.
Nao e validacao nem medida de acuracia; nao inventa altura/WD/coeficientes.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .execution import EQUATIONS, execute_equation
from .protocol import (
    VALID_UNIT,
    classify_dap_domain,
    validate_equation_registry,
)

DAP_BINS = [10.0, 20.0, 30.0, 50.0, float("inf")]
DAP_LABELS = ["10-20", "20-30", "30-50", ">=50"]


def classify_registry_equations(registry: pd.DataFrame) -> dict[str, Any]:
    """Valida o registry (protocolo) e separa executaveis de bloqueadas."""
    validation = validate_equation_registry(registry)
    executable: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    for _, row in registry.iterrows():
        eq_id = str(row["equation_id"])
        status = str(row.get("status") or "").strip()
        unit = str(row.get("unidade_agb") or "").strip()
        if eq_id in EQUATIONS and status == "padrao" and unit == VALID_UNIT:
            executable.append({
                "equation_id": eq_id,
                "status": status,
                "unit": unit,
                "d_min_cm": float(row["d_min_cm"])
                if pd.notna(row.get("d_min_cm")) else None,
                "d_max_cm": float(row["d_max_cm"])
                if pd.notna(row.get("d_max_cm")) else None,
                "requires": list(EQUATIONS[eq_id]["required"]),
                "reference": EQUATIONS[eq_id]["reference"],
            })
        else:
            if status == "catalogo":
                reason = "catalogo_sem_coeficientes_validados"
            elif status == "pendente_coeficientes":
                reason = "pendente_coeficientes"
            elif eq_id not in EQUATIONS:
                reason = "nao_vetada_para_execucao"
            elif status != "padrao":
                reason = f"status_{status or 'vazio'}"
            else:
                reason = f"unidade_{unit or 'vazia'}"
            blocked.append({
                "equation_id": eq_id,
                "status": status,
                "unit": unit,
                "reason": reason,
            })
    return {
        "validation": validation,
        "executable": executable,
        "blocked": blocked,
        "n_executable": len(executable),
        "n_blocked": len(blocked),
    }


def _quantiles(values: np.ndarray) -> dict[str, float | None]:
    vals = np.asarray(values, dtype="float64")
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return {"n": 0, "min": None, "p25": None, "median": None,
                "mean": None, "p75": None, "max": None}
    return {
        "n": int(len(vals)),
        "min": float(np.min(vals)),
        "p25": float(np.quantile(vals, 0.25)),
        "median": float(np.median(vals)),
        "mean": float(np.mean(vals)),
        "p75": float(np.quantile(vals, 0.75)),
        "max": float(np.max(vals)),
    }


def run_tree_sensitivity(
    trees: pd.DataFrame,
    *,
    dap_col: str = "dap_cm",
    group_col: str = "group",
    plot_col: str = "plot_id",
    area_col: str | None = "area_ha",
    min_dap_cm: float = 10.0,
    height_col: str = "height_m",
    wd_col: str = "wd_g_cm3",
    dataset_label: str = "dataset",
) -> dict[str, Any]:
    """Sensibilidade por DAP/parcela/equacao sem alegar acuracia."""
    frame = trees.copy()
    if dap_col not in frame.columns:
        raise KeyError(f"{dataset_label}: coluna DAP ausente {dap_col}")
    dap = pd.to_numeric(frame[dap_col], errors="coerce")
    domain = classify_dap_domain(
        dap.to_numpy(dtype="float64"), d_min_cm=min_dap_cm, d_max_cm=None,
    )
    status = pd.Series(domain, index=frame.index)
    in_domain = status == "dentro"
    counts = {
        "n_total": int(len(frame)),
        "n_in_domain": int(in_domain.sum()),
        "n_below_min_cm": int((status == "abaixo_dominio").sum()),
        "n_invalid_dap": int((status == "dap_invalido").sum()),
    }
    work = frame.loc[in_domain].copy()
    work["_dap"] = dap.loc[in_domain].astype("float64")
    groups = (
        work[group_col].astype(str).str.strip().str.lower()
        if group_col in work.columns else pd.Series("tree", index=work.index)
    )
    groups = groups.where(groups.isin({"tree", "palm", "palmeira", "liana"}), "tree")
    work["_group"] = groups.replace({"palmeira": "palm"})
    group_counts = {
        str(k): int(v) for k, v in work["_group"].value_counts().items()
    }
    # Chave 2005 moist (arvores e alternativa para todos)
    moist = execute_equation(
        work.assign(dap_cm=work["_dap"]), "AGB_Chave_2005_moist",
        dap_col="dap_cm", min_dap_cm=min_dap_cm,
    )
    primary = pd.Series(np.nan, index=work.index, dtype="float64")
    trees_mask = work["_group"] == "tree"
    primary.loc[trees_mask] = moist.loc[trees_mask, "agb_mg"].to_numpy()
    equations_executed = ["AGB_Chave_2005_moist"]
    blocked: list[dict[str, str]] = []
    if "liana" in group_counts:
        lianas = work[work["_group"] == "liana"]
        liana_exec = execute_equation(
            lianas.assign(dap_cm=lianas["_dap"]), "AGB_liana_ORNL",
            dap_col="dap_cm", min_dap_cm=min_dap_cm,
        )
        primary.loc[lianas.index] = liana_exec["agb_mg"].to_numpy()
        equations_executed.append("AGB_liana_ORNL")
    if "palm" in group_counts:
        palms = work[work["_group"] == "palm"]
        palm_exec = execute_equation(
            palms.assign(dap_cm=palms["_dap"]), "AGB_palmeira_ORNL",
            dap_col="dap_cm", min_dap_cm=min_dap_cm,
        )
        primary.loc[palms.index] = palm_exec["agb_mg"].to_numpy()
        equations_executed.append("AGB_palmeira_ORNL")

    # 3-var / Chave 2014 exigem altura total e WD completos
    h_ok = bool(
        height_col in work.columns and work[height_col].notna().all()
        and work[height_col].astype(str).str.strip().ne("").all()
        and len(work) > 0
    )
    wd_ok = bool(
        wd_col in work.columns and work[wd_col].notna().all()
        and work[wd_col].astype(str).str.strip().ne("").all()
        and len(work) > 0
    )
    if h_ok:
        work["_height"] = pd.to_numeric(work[height_col], errors="coerce")
        h_ok = bool(np.isfinite(work["_height"].to_numpy(dtype="float64")).all())
    if wd_ok:
        work["_wd"] = pd.to_numeric(work[wd_col], errors="coerce")
        wd_ok = bool(np.isfinite(work["_wd"].to_numpy(dtype="float64")).all())
    three_var: dict[str, Any] | None = None
    if h_ok and wd_ok:
        work3 = work.assign(
            dap_cm=work["_dap"], height_m=work["_height"], wd_g_cm3=work["_wd"],
        )
        exec3 = execute_equation(
            work3, "AGB_Chave_2005_3var", dap_col="dap_cm",
            height_col="height_m", wd_col="wd_g_cm3", min_dap_cm=min_dap_cm,
        )
        exec4 = execute_equation(
            work3, "AGB_Chave_2014", dap_col="dap_cm",
            height_col="height_m", wd_col="wd_g_cm3", min_dap_cm=min_dap_cm,
        )
        equations_executed += ["AGB_Chave_2005_3var", "AGB_Chave_2014"]
        three_var = {
            "executed": True,
            "primary_total_mg": float(primary.sum()),
            "three_var_total_mg": float(exec3["agb_mg"].sum()),
            "chave2014_total_mg": float(exec4["agb_mg"].sum()),
        }
    else:
        reasons = []
        if not h_ok:
            reasons.append("height_total_missing_or_incomplete")
        if not wd_ok:
            reasons.append("wood_density_missing_or_incomplete")
        blocked.append({
            "equation_id": "AGB_Chave_2005_3var",
            "reason": "; ".join(reasons),
        })
        blocked.append({
            "equation_id": "AGB_Chave_2014",
            "reason": "; ".join(reasons),
        })
        three_var = {"executed": False, "reasons": reasons}

    moist_values = moist["agb_mg"].to_numpy(dtype="float64")
    primary_values = primary.to_numpy(dtype="float64")
    alt_total = float(np.nansum(moist_values))
    primary_total = float(np.nansum(primary_values))
    delta = alt_total - primary_total
    delta_fraction = (delta / primary_total) if primary_total > 0 else None
    work["_primary_mg"] = primary_values
    work["_alternative_mg"] = moist_values
    work["_dap_class"] = pd.cut(
        work["_dap"], bins=DAP_BINS, labels=DAP_LABELS,
        include_lowest=True, right=False,
    ).astype(str)
    by_dap_class = []
    for label in DAP_LABELS:
        sub = work[work["_dap_class"] == label]
        if len(sub) == 0:
            continue
        pt = float(np.nansum(sub["_primary_mg"]))
        at = float(np.nansum(sub["_alternative_mg"]))
        by_dap_class.append({
            "dap_class_cm": label,
            "n": int(len(sub)),
            "n_palm": int((sub["_group"] == "palm").sum()),
            "primary_total_mg": pt,
            "alternative_all_moist_total_mg": at,
            "delta_mg": at - pt,
            "delta_fraction": ((at - pt) / pt) if pt > 0 else None,
        })
    per_plot = []
    if plot_col in work.columns:
        grouped = work.groupby(plot_col, sort=True)
        for plot_id, sub in grouped:
            area = None
            if area_col and area_col in sub.columns:
                area_values = pd.to_numeric(sub[area_col], errors="coerce")
                if area_values.notna().any():
                    area = float(area_values.dropna().iloc[0])
            pt = float(np.nansum(sub["_primary_mg"]))
            at = float(np.nansum(sub["_alternative_mg"]))
            per_plot.append({
                "plot_id": str(plot_id),
                "n_valid": int(len(sub)),
                "area_ha": area,
                "primary_total_mg": pt,
                "alternative_total_mg": at,
                "primary_mg_ha": (pt / area) if area else None,
                "alternative_mg_ha": (at / area) if area else None,
                "delta_fraction": ((at - pt) / pt) if pt > 0 else None,
            })
    primary_plot_vals = np.array([
        p["primary_mg_ha"] if p["primary_mg_ha"] is not None
        else p["primary_total_mg"] for p in per_plot
    ])
    alt_plot_vals = np.array([
        p["alternative_mg_ha"] if p["alternative_mg_ha"] is not None
        else p["alternative_total_mg"] for p in per_plot
    ])
    return {
        "dataset": dataset_label,
        "n_rows_input": int(len(frame)),
        "domain": {
            "declared_min_dap_cm": float(min_dap_cm),
            "declared_max_dap_cm": None,
            "counts": counts,
            "group_counts": group_counts,
            "dap_min_in_domain_cm": (
                float(work["_dap"].min()) if len(work) else None
            ),
            "dap_max_in_domain_cm": (
                float(work["_dap"].max()) if len(work) else None
            ),
        },
        "equations_executed": equations_executed,
        "blocked_equations": blocked,
        "primary_total_mg": primary_total,
        "alternative_all_moist_total_mg": alt_total,
        "delta_mg": delta,
        "delta_fraction": delta_fraction,
        "palm_share_primary_agb": (
            float(np.nansum(primary_values[work["_group"].to_numpy() == "palm"]))
            / primary_total if primary_total > 0
            and "palm" in group_counts else 0.0
        ),
        "three_var": three_var,
        "by_dap_class": by_dap_class,
        "plot_level": {
            "plot_col": plot_col,
            "area_col": area_col,
            "n_plots": int(len(per_plot)),
            "primary": _quantiles(primary_plot_vals),
            "alternative_all_moist": _quantiles(alt_plot_vals),
            "n_plots_with_abs_delta_gt_10pct": int(sum(
                1 for p in per_plot
                if p["delta_fraction"] is not None
                and abs(p["delta_fraction"]) > 0.10
            )),
            "plots": per_plot,
        },
        "limitations": [
            "Sensibilidade diagnostica; nao e validacao de campo nem acuracia.",
            "Sem altura total/WD completos, Chave 2005 3-var e Chave 2014 ficam "
            "bloqueadas; nenhum valor foi imputado.",
            "Equacoes de catalogo/pendentes de coeficientes nao foram executadas.",
        ],
    }


__all__ = [
    "DAP_BINS",
    "DAP_LABELS",
    "classify_registry_equations",
    "run_tree_sensitivity",
]
