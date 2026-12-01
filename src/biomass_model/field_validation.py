"""Validacao de campo a partir de arvores, preservando o suporte nativo.

- arvore continua arvore; nao recebe coordenada da parcela;
- parcela continua parcela; coordenada de parcela nao vira coordenada de arvore;
- sem area, nao se calcula Mg/ha;
- sem data/coordenada precisa, o resultado e T3 (execucao de equacao), nao T2.

Uso:
  python -m biomass_model.cli field-validation \
    --trees data/raw/inventarios/rainfor/data/tree_data.csv \
    --out data/processed/field_validation/rainfor \
    --plot-col Plot_number --dap-col DBH --dap-unit mm \
    --equation AGB_Chave_2005_moist
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .allometry.execution import EQUATIONS, aggregate_plots, execute_equation
from .evidence import classify_evidence, roles_text
from .support import spatial_summary


def _metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    mask = np.isfinite(y) & np.isfinite(pred)
    y, pred = y[mask], pred[mask]
    if not len(y):
        return {"n": 0, "r2": float("nan"), "rmse": float("nan"),
                "mae": float("nan"), "bias": float("nan")}
    residual = pred - y
    ss_res = float((residual ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {
        "n": int(len(y)),
        "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan"),
        "rmse": float(np.sqrt((residual ** 2).mean())),
        "mae": float(np.abs(residual).mean()),
        "bias": float(residual.mean()),
    }


def run_field_validation(
    trees_csv: str | Path,
    out_prefix: str | Path,
    *,
    equation: str = "AGB_Chave_2005_moist",
    plot_col: str = "plot_id",
    dap_col: str = "dap_cm",
    dap_unit: str = "cm",
    height_col: str | None = None,
    wd_col: str | None = None,
    area_col: str | None = None,
    date_col: str | None = None,
    lon_col: str | None = None,
    lat_col: str | None = None,
    coord_decimals: int | None = None,
    min_dap_cm: float | None = 5.0,
    predictions: str | Path | None = None,
    pred_id_col: str | None = None,
    pred_col: str = "pred",
) -> dict[str, Any]:
    trees = pd.read_csv(trees_csv)
    if plot_col not in trees.columns:
        raise ValueError(f"coluna de parcela ausente: {plot_col}")
    if dap_col not in trees.columns:
        raise ValueError(f"coluna de DAP ausente: {dap_col}")

    trees = trees.copy()
    trees["dap_cm"] = pd.to_numeric(trees[dap_col], errors="coerce")
    unit = str(dap_unit).lower()
    if unit in {"mm", "milimetro", "milimetros"}:
        trees["dap_cm"] = trees["dap_cm"] / 10.0
    elif unit not in {"cm", "centimetro", "centimetros"}:
        raise ValueError(f"unidade de DAP nao reconhecida: {dap_unit}")
    if height_col and height_col in trees.columns:
        trees["height_m"] = pd.to_numeric(trees[height_col], errors="coerce")
    if wd_col and wd_col in trees.columns:
        trees["wd_g_cm3"] = pd.to_numeric(trees[wd_col], errors="coerce")
    if area_col and area_col in trees.columns:
        trees["area_ha"] = pd.to_numeric(trees[area_col], errors="coerce")

    executed = execute_equation(
        trees, equation, dap_col="dap_cm", height_col="height_m",
        wd_col="wd_g_cm3", min_dap_cm=min_dap_cm,
    )
    plots = aggregate_plots(
        executed, plot_col=plot_col,
        area_col="area_ha" if area_col and "area_ha" in executed.columns else None,
    )

    # Coordenada de parcela: fica somente na tabela de parcelas.
    if lon_col and lat_col and {lon_col, lat_col} <= set(trees.columns):
        coord = trees.groupby(plot_col)[[lon_col, lat_col]].first().reset_index()
        plots = plots.merge(coord, on=plot_col, how="left")
        plots["location_accuracy_m"] = (
            spatial_decimals_accuracy(coord_decimals)
            if coord_decimals is not None else np.nan
        )
    else:
        plots["location_accuracy_m"] = np.nan

    has_area = bool(
        area_col and "area_ha" in executed.columns
        and np.isfinite(pd.to_numeric(executed["area_ha"], errors="coerce")).any()
    )
    has_date = bool(date_col and date_col in trees.columns)
    coord_accuracy = (
        float(plots["location_accuracy_m"].iloc[0])
        if len(plots) and np.isfinite(plots["location_accuracy_m"]).any() else None
    )
    evidence = classify_evidence(
        has_agb=True, has_area=has_area, has_date=has_date,
        coord_accuracy_m=coord_accuracy, has_tree_level=True,
    )
    spatial = spatial_summary(
        "plot", location_accuracy_m=coord_accuracy,
        support_area_ha=float(executed["area_ha"].median())
        if has_area else None,
    )
    flags = [
        f"equation:{equation}",
        f"dap_unit:{unit}",
        f"min_dap_cm:{min_dap_cm}" if min_dap_cm is not None else "min_dap_cm:none",
        "area_known" if has_area else "area_missing",
        "no_density_without_area" if not has_area else "density_available",
        "tree_location_not_independent",
    ]
    if coord_accuracy is not None:
        flags.append(f"plot_coord_accuracy_{coord_accuracy:.1f}m")
    if len(plots):
        for key, value in spatial.items():
            flags.append(f"{key}:{value}")
    plots["evidence_tier"] = evidence.tier
    plots["fit_for_use"] = roles_text(evidence.roles)
    plots["support_type"] = "plot"
    plots["spatial_use"] = spatial["spatial_use_1km"]
    plots["quality_flags"] = ";".join(flags)
    plots["agb_equation"] = equation

    executed["evidence_tier"] = "T3"
    executed["fit_for_use"] = "equation"
    executed["support_type"] = "tree"
    executed["spatial_use"] = "no_location"
    executed["quality_flags"] = ";".join(flags)

    out_prefix = Path(out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    tree_out = out_prefix.with_name(out_prefix.name + "_trees.csv")
    plot_out = out_prefix.with_name(out_prefix.name + "_plots.csv")
    tree_cols = [c for c in (
        plot_col, "dap_cm", "height_m", "wd_g_cm3", "agb_mg", "agb_status",
        "equation_id", "equation_reference", "evidence_tier", "fit_for_use",
        "support_type", "spatial_use", "quality_flags",
    ) if c in executed.columns]
    executed[tree_cols].to_csv(tree_out, index=False, encoding="utf-8")
    plots.to_csv(plot_out, index=False, encoding="utf-8")

    report: dict[str, Any] = {
        "trees_csv": str(trees_csv),
        "equation": equation,
        "equation_reference": EQUATIONS[equation]["reference"],
        "equation_unit": EQUATIONS[equation]["unit"],
        "n_trees": int(len(executed)),
        "n_trees_valid": int(executed["agb_mg"].notna().sum()),
        "n_below_domain": int((executed["agb_status"] == "abaixo_dominio").sum()),
        "n_invalid": int((executed["agb_status"] != "ok").sum()),
        "status_counts": {
            str(k): int(v) for k, v in executed["agb_status"].value_counts().items()
        },
        "n_plots": int(len(plots)),
        "area_available": has_area,
        "density_available": has_area,
        "agb_total_mg": float(executed["agb_mg"].sum()),
        "agb_total_by_plot_mg": {
            str(row[plot_col]): float(row["agb_total_mg"])
            for _, row in plots.iterrows()
        },
        "evidence_tier": evidence.tier,
        "fit_for_use": list(evidence.roles),
        "reasons": list(evidence.reasons),
        "spatial_use_30m": spatial["spatial_use_30m"],
        "spatial_use_1km": spatial["spatial_use_1km"],
        "quality_flags": flags,
        "trees_out": str(tree_out),
        "plots_out": str(plot_out),
    }
    if has_area:
        density = plots["agb_mg_ha"].dropna()
        report["agb_mg_ha"] = {
            "min": float(density.min()), "p50": float(density.median()),
            "max": float(density.max()), "media": float(density.mean()),
        }

    if predictions is not None:
        pred = pd.read_csv(predictions)
        id_col = pred_id_col or plot_col
        if id_col not in pred.columns or pred_col not in pred.columns:
            raise ValueError(f"predicoes exigem colunas {id_col!r} e {pred_col!r}")
        merged = plots.merge(
            pred[[id_col, pred_col]], left_on=plot_col, right_on=id_col,
            how="inner",
        )
        report["comparison"] = _metrics(
            merged["agb_mg_ha"].to_numpy(dtype="float64"),
            merged[pred_col].to_numpy(dtype="float64"),
        )
        comp_path = out_prefix.with_name(out_prefix.name + "_comparison.csv")
        merged.to_csv(comp_path, index=False, encoding="utf-8")
        report["comparison_out"] = str(comp_path)

    report_path = out_prefix.with_name(out_prefix.name + "_report.json")
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    report["report"] = str(report_path)
    return report


def spatial_decimals_accuracy(decimals: int | None) -> float:
    if decimals is None:
        return float("nan")
    return 55660.0 / (10 ** max(int(decimals), 0))
