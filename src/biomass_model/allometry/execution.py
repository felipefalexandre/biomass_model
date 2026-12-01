"""Execucao de equacoes alometricas vetadas, por arvore e por parcela.

Somente equacoes com coeficientes conhecidos e unidades declaradas entram aqui.
As 222 equacoes do painel SFB ficam catalogadas em
`data/reference/equacoes_alometricas.csv`, mas nao sao avaliadas por `eval`:
cada uma precisa ser transcrita e validada antes de executar.

Unidades:
- DAP em cm, H em m, WD em g/cm3;
- saida `agb_mg` em Mg por arvore;
- `agb_mg_ha` = soma(Mg) / area_ha.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import chave2005, liana_agb, palm_agb

CHAVE2014_REFERENCE = "Chave et al. 2014, Glob. Change Biol., doi:10.1111/gcb.12629"
CHAVE2005_MOIST_REFERENCE = (
    "Chave et al. 2005, Oecologia, doi:10.1007/s00442-005-0100-x"
)

EQUATIONS: dict[str, dict] = {
    "AGB_Chave_2014": {
        "required": ("dap_cm", "height_m", "wd_g_cm3"),
        "reference": CHAVE2014_REFERENCE,
        "unit": "Mg/arvore",
    },
    "AGB_Chave_2005_moist": {
        "required": ("dap_cm",),
        "reference": CHAVE2005_MOIST_REFERENCE,
        "unit": "Mg/arvore",
    },
    "AGB_Chave_2005_3var": {
        "required": ("dap_cm", "height_m", "wd_g_cm3"),
        "reference": CHAVE2005_MOIST_REFERENCE,
        "unit": "Mg/arvore",
    },
    "AGB_palmeira_ORNL": {
        "required": ("dap_cm",),
        "reference": "Adaptador ORNL (docs/38)",
        "unit": "Mg/arvore",
    },
    "AGB_liana_ORNL": {
        "required": ("dap_cm",),
        "reference": "Adaptador ORNL (docs/38)",
        "unit": "Mg/arvore",
    },
}


def chave2014(dap_cm, height_m, wd_g_cm3):
    """Chave 2014 pantropical; retorna Mg/arvore."""
    dap = np.asarray(dap_cm, dtype="float64")
    height = np.asarray(height_m, dtype="float64")
    wd = np.asarray(wd_g_cm3, dtype="float64")
    out = np.full(np.broadcast(dap, height, wd).shape, np.nan)
    valid = (np.isfinite(dap) & np.isfinite(height) & np.isfinite(wd)
             & (dap > 0) & (height > 0) & (wd > 0))
    out[valid] = 0.0673 * (wd[valid] * dap[valid] ** 2 * height[valid]) ** 0.976 / 1000.0
    return out


def chave2005_moist(dap_cm):
    """Chave 2005 para floresta umida, somente DAP; retorna Mg/arvore."""
    dap = np.asarray(dap_cm, dtype="float64")
    out = np.full(dap.shape, np.nan)
    valid = np.isfinite(dap) & (dap > 0)
    logd = np.log(dap[valid])
    out[valid] = np.exp(
        -1.499 + 2.148 * logd + 0.207 * logd ** 2 - 0.0281 * logd ** 3
    ) / 1000.0
    return out


def _evaluate(frame: pd.DataFrame, equation: str) -> np.ndarray:
    if equation == "AGB_Chave_2014":
        return chave2014(frame["dap_cm"], frame["height_m"], frame["wd_g_cm3"])
    if equation == "AGB_Chave_2005_moist":
        return chave2005_moist(frame["dap_cm"])
    if equation == "AGB_Chave_2005_3var":
        return np.array([
            chave2005(dap, height, wd)
            for dap, height, wd in zip(
                frame["dap_cm"], frame["height_m"], frame["wd_g_cm3"]
            )
        ], dtype="float64")
    if equation == "AGB_palmeira_ORNL":
        return np.array([palm_agb(dap) for dap in frame["dap_cm"]], dtype="float64")
    if equation == "AGB_liana_ORNL":
        return np.array([liana_agb(dap) for dap in frame["dap_cm"]], dtype="float64")
    raise KeyError(f"equacao nao suportada para execucao: {equation}")


def execute_equation(
    trees: pd.DataFrame,
    equation: str = "AGB_Chave_2005_moist",
    *,
    dap_col: str = "dap_cm",
    height_col: str = "height_m",
    wd_col: str = "wd_g_cm3",
    min_dap_cm: float | None = None,
) -> pd.DataFrame:
    """Executa uma equacao vetada e marca cada arvore com status."""
    if equation not in EQUATIONS:
        raise KeyError(
            f"equacao {equation!r} nao esta vetada; disponiveis: {sorted(EQUATIONS)}"
        )
    frame = trees.copy()
    if dap_col != "dap_cm":
        frame["dap_cm"] = pd.to_numeric(frame[dap_col], errors="coerce")
    if height_col and height_col in frame.columns and height_col != "height_m":
        frame["height_m"] = pd.to_numeric(frame[height_col], errors="coerce")
    if wd_col and wd_col in frame.columns and wd_col != "wd_g_cm3":
        frame["wd_g_cm3"] = pd.to_numeric(frame[wd_col], errors="coerce")

    required = EQUATIONS[equation]["required"]
    if "dap_cm" not in frame.columns:
        raise ValueError(f"equacao {equation} exige coluna dap_cm")
    for column in required:
        if column not in frame.columns:
            frame[column] = np.nan

    status = np.full(len(frame), "ok", dtype=object)
    below = (
        np.isfinite(frame["dap_cm"])
        & (frame["dap_cm"] < float(min_dap_cm))
        if min_dap_cm is not None else np.zeros(len(frame), dtype=bool)
    )
    status[below] = "abaixo_dominio"

    agb = _evaluate(frame, equation)
    invalid = ~np.isfinite(agb)
    if "height_m" in required:
        status[invalid & ~np.isfinite(frame["height_m"])] = "altura_ausente"
    if "wd_g_cm3" in required:
        status[invalid & ~np.isfinite(frame["wd_g_cm3"])] = "wd_ausente"
    status[invalid & (status == "ok")] = "dap_invalido"
    status[below] = "abaixo_dominio"
    agb[below] = np.nan

    frame["agb_mg"] = agb
    frame["agb_status"] = status
    frame["equation_id"] = equation
    frame["equation_reference"] = EQUATIONS[equation]["reference"]
    return frame


def aggregate_plots(
    trees: pd.DataFrame,
    *,
    plot_col: str = "plot_id",
    area_col: str | None = None,
    agb_col: str = "agb_mg",
) -> pd.DataFrame:
    """Agrega AGB por parcela e calcula Mg/ha quando a area e conhecida."""
    if plot_col not in trees.columns:
        raise ValueError(f"coluna de parcela ausente: {plot_col}")
    valid = trees[trees[agb_col].notna()].copy()
    grouped = valid.groupby(plot_col).agg(
        n_trees=(agb_col, "size"),
        agb_total_mg=(agb_col, "sum"),
        dap_mean_cm=("dap_cm", "mean"),
        dap_max_cm=("dap_cm", "max"),
    ).reset_index()
    counts = trees.groupby(plot_col).size().rename("n_trees_total").reset_index()
    grouped = grouped.merge(counts, on=plot_col, how="outer")
    grouped["n_trees"] = grouped["n_trees"].fillna(0).astype(int)
    grouped["n_invalid"] = grouped["n_trees_total"] - grouped["n_trees"]
    if area_col and area_col in trees.columns:
        area = trees.groupby(plot_col)[area_col].first().reset_index()
        area[area_col] = pd.to_numeric(area[area_col], errors="coerce")
        grouped = grouped.merge(area, on=plot_col, how="left")
        grouped["agb_mg_ha"] = grouped["agb_total_mg"] / grouped[area_col]
    else:
        grouped["agb_mg_ha"] = np.nan
        grouped["area_ha"] = np.nan
    return grouped.sort_values(plot_col).reset_index(drop=True)
