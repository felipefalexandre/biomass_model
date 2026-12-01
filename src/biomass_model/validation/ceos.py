"""Checagens alinhadas ao protocolo CEOS/WGCV/LPV de validação de AGB.

Referência: Duncanson et al. (2021), Aboveground Woody Biomass Product
Validation Good Practices Protocol, v1.0, doi:10.5067/doc/ceoswgcv/lpv/agb.001.

O módulo não transforma o produto em “validado”: ele verifica se a base de
referência e o relatório têm os requisitos mínimos do protocolo e calcula
métricas com a terminologia recomendada (desvio sistemático, RMSD, por classe).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

CEOS_STAGES = {
    0: "sem validação (beta)",
    1: "validação com <30 locais/períodos",
    2: ">30 locais/períodos, consistência espacial/temporal, publicação",
    3: "incerteza quantificada + boas práticas + publicação",
    4: "atualização sistemática e fiducial reference measurements",
}


def uncertainty_budget(
    *,
    map_sd: float,
    plot_measurement_sd: float,
    positional_sd: float,
    within_pixel_sampling_sd: float,
    harmonization_sd: float,
) -> dict[str, float]:
    """Orçamento de incerteza do protocolo (componentes independentes).

    Variância total = soma das variâncias; a hipótese de independência precisa
    ser declarada. Unidade: Mg/ha (ou a mesma da AGBD).
    """
    components = {
        "map": float(map_sd),
        "plot_measurement": float(plot_measurement_sd),
        "positional": float(positional_sd),
        "within_pixel_sampling": float(within_pixel_sampling_sd),
        "harmonization": float(harmonization_sd),
    }
    total_variance = sum(value ** 2 for value in components.values())
    return {**components, "total_sd": float(np.sqrt(total_variance))}


def screen_reference_plots(
    frame: pd.DataFrame,
    *,
    map_year: int | None = None,
    plot_col: str = "plot_id",
    min_area_ha: float = 0.25,
    max_temporal_lag_years: float = 2.0,
    max_location_accuracy_m: float = 30.0,
    min_coord_decimals: int = 4,
    require_independent: bool = True,
) -> pd.DataFrame:
    """Aplica os critérios mínimos de triagem do CEOS (cap. 6.2.1).

    Colunas esperadas: `plot_id`, `agb_mg_ha`, `support_area_ha`,
    `allometric_equation`, `biomass_definition`, `reference_date` ou `year`,
    `location_accuracy_m` ou `coord_decimals`, e `independent` (se exigido).
    """
    if plot_col != "plot_id" and plot_col in frame.columns:
        frame = frame.rename(columns={plot_col: "plot_id"})
    required = {"plot_id", "agb_mg_ha", "support_area_ha"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"triagem CEOS exige colunas: {missing}")

    out = frame.copy()
    year = _year_series(out)
    area = pd.to_numeric(out["support_area_ha"], errors="coerce")
    accuracy = (
        pd.to_numeric(out["location_accuracy_m"], errors="coerce")
        if "location_accuracy_m" in out.columns else pd.Series(np.nan, index=out.index)
    )
    decimals = (
        pd.to_numeric(out["coord_decimals"], errors="coerce")
        if "coord_decimals" in out.columns else pd.Series(np.nan, index=out.index)
    )
    upscaled = _as_bool_series(out["upscaled"]) if "upscaled" in out.columns else pd.Series(False, index=out.index)

    metadata = (
        _nonempty(out, "allometric_equation")
        & _nonempty(out, "biomass_definition")
        & year.notna()
    )
    allometry = _nonempty(out, "allometric_equation")
    if "allometry_in_domain" in out.columns:
        domain = out["allometry_in_domain"]
        known = domain.notna()
        allometry &= (~known | _as_bool_series(domain))
    definition = out["biomass_definition"].astype(str).str.lower().str.contains(
        "above|acima|agb", regex=True, na=False,
    ) if "biomass_definition" in out.columns else pd.Series(False, index=out.index)
    area_ok = (area >= float(min_area_ha)) | upscaled
    coord_ok = (
        (accuracy <= float(max_location_accuracy_m))
        | (decimals >= float(min_coord_decimals))
    )
    temporal_checked = map_year is not None
    temporal_ok = (
        (year - float(map_year)).abs() <= float(max_temporal_lag_years)
        if temporal_checked else pd.Series(True, index=out.index)
    )
    if require_independent:
        independent = (
            _as_bool_series(out["independent"])
            if "independent" in out.columns else pd.Series(False, index=out.index)
        )
    else:
        independent = pd.Series(True, index=out.index)

    out["criterion_metadata"] = metadata
    out["criterion_allometry"] = allometry
    out["criterion_definition"] = definition
    out["criterion_area"] = area_ok
    out["criterion_coords"] = coord_ok
    out["criterion_temporal"] = temporal_ok
    out["temporal_checked"] = temporal_checked
    out["criterion_independent"] = independent
    criteria = [column for column in out.columns if column.startswith("criterion_")]
    out["n_fail"] = (~out[criteria]).sum(axis=1)
    critical_ok = allometry & definition & metadata
    out["ceos_level"] = np.where(
        out["n_fail"] == 0, "full",
        np.where(critical_ok & (out["n_fail"] <= 2), "conditional", "fail"),
    )
    return out


def ceos_metrics(
    observed,
    predicted,
    *,
    lower=None,
    upper=None,
    class_edges: tuple[float, ...] = (0, 50, 100, 200, 300, float("inf")),
) -> dict[str, Any]:
    """Métricas CEOS: desvio sistemático, RMSD, MAE, R², inclinação e cobertura."""
    y = np.asarray(observed, dtype="float64")
    p = np.asarray(predicted, dtype="float64")
    mask = np.isfinite(y) & np.isfinite(p)
    y, p = y[mask], p[mask]
    if not len(y):
        return {"n": 0}
    residual = p - y
    ss_res = float((residual ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    slope, intercept = (
        np.polyfit(y, p, 1) if len(y) >= 2 and np.ptp(y) > 0 else (np.nan, np.nan)
    )
    result: dict[str, Any] = {
        "n": int(len(y)),
        "systematic_deviation": float(residual.mean()),
        "rmsd": float(np.sqrt((residual ** 2).mean())),
        "mae": float(np.abs(residual).mean()),
        "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan"),
        "slope": float(slope),
        "intercept": float(intercept),
        "mean_observed": float(y.mean()),
        "mean_predicted": float(p.mean()),
    }
    if lower is not None and upper is not None:
        lo = np.asarray(lower, dtype="float64")[mask]
        hi = np.asarray(upper, dtype="float64")[mask]
        valid = np.isfinite(lo) & np.isfinite(hi)
        if valid.any():
            result["interval_coverage"] = float(
                ((y[valid] >= lo[valid]) & (y[valid] <= hi[valid])).mean()
            )
            result["interval_width_mean"] = float((hi[valid] - lo[valid]).mean())

    edges = np.asarray(class_edges, dtype="float64")
    by_class = []
    for low, high in zip(edges[:-1], edges[1:]):
        selection = (y >= low) & (y < high)
        if not selection.any():
            continue
        sub = _basic_metrics(y[selection], p[selection])
        sub["class"] = f"{low:g}-{high:g}" if np.isfinite(high) else f">={low:g}"
        by_class.append(sub)
    result["by_class"] = by_class
    return result


def _basic_metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    residual = p - y
    ss_res = float((residual ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {
        "n": int(len(y)),
        "systematic_deviation": float(residual.mean()),
        "rmsd": float(np.sqrt((residual ** 2).mean())),
        "mae": float(np.abs(residual).mean()),
        "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan"),
    }


def _nonempty(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(False, index=frame.index)
    return frame[column].astype(str).str.strip().ne("")


def _as_bool_series(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.fillna(False)
    return series.astype(str).str.strip().str.lower().isin(
        {"true", "1", "yes", "y", "sim"}
    )


def _year_series(frame: pd.DataFrame) -> pd.Series:
    if "reference_date" in frame.columns:
        return pd.to_datetime(
            frame["reference_date"], errors="coerce"
        ).dt.year.astype("float64")
    if "year" in frame.columns:
        return pd.to_numeric(frame["year"], errors="coerce")
    return pd.Series(np.nan, index=frame.index)


def load_and_screen(path: str | Path, **kwargs) -> pd.DataFrame:
    return screen_reference_plots(pd.read_csv(path), **kwargs)
