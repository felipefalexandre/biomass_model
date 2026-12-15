"""Checagens alinhadas ao protocolo CEOS/WGCV/LPV de validação de AGB.

Referência: Duncanson et al. (2021), Aboveground Woody Biomass Product
Validation Good Practices Protocol, v1.0, doi:10.5067/doc/ceoswgcv/lpv/agb.001.

O módulo não transforma o produto em “validado”: ele verifica se a base de
referência e o relatório têm os requisitos mínimos do protocolo e calcula
métricas com a terminologia recomendada (desvio sistemático, RMSD, por classe).
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

CEOS_STAGES = {
    0: "sem validação (beta)",
    1: "validação preliminar (amostra limitada)",
    2: "validação com consistência espacial/temporal e publicação",
    3: "incerteza quantificada + boas práticas + publicação",
    4: "atualização sistemática e fiducial reference measurements",
}

#: Tabela de origem dos critérios. Separa explicitamente requisitos do protocolo
#: CEOS/WGCV/LPV dos critérios do projeto (docs/44, docs/125, docs/127); nenhum
#: critério local é atribuído ao CEOS.
CRITERIA_ORIGINS: list[dict[str, Any]] = [
    {
        "criterion": "criterion_area",
        "scope": "ceos",
        "rule": ">= 0.25 ha de suporte (ou upscaled declarado)",
        "origin": "CEOS/WGCV/LPV (Duncanson et al. 2021, cap. 6.2.1)",
    },
    {
        "criterion": "criterion_coords",
        "scope": "ceos",
        "rule": "precisão <= 30 m ou >= 4 casas decimais (protocolo cita 4-6 casas)",
        "origin": "CEOS/WGCV/LPV (Duncanson et al. 2021)",
    },
    {
        "criterion": "criterion_temporal",
        "scope": "ceos",
        "rule": "|ano da parcela - ano do mapa| <= 2 anos (default; ±10 anos apenas "
                "com crescimento-mortalidade declarado)",
        "origin": "CEOS/WGCV/LPV (Duncanson et al. 2021)",
    },
    {
        "criterion": "criterion_metadata",
        "scope": "ceos",
        "rule": "equação alométrica, definição de biomassa e data/ano presentes",
        "origin": "CEOS/WGCV/LPV (Duncanson et al. 2021)",
    },
    {
        "criterion": "criterion_allometry",
        "scope": "ceos",
        "rule": "equação alométrica informada e dentro do domínio quando declarado",
        "origin": "CEOS/WGCV/LPV (Duncanson et al. 2021)",
    },
    {
        "criterion": "criterion_definition",
        "scope": "ceos",
        "rule": "definição de biomassa acima do solo (AGB)",
        "origin": "CEOS/WGCV/LPV (Duncanson et al. 2021)",
    },
    {
        "criterion": "project_criterion_independent",
        "scope": "projeto",
        "rule": "parcela independente do treino (independent=true)",
        "origin": "critério do projeto (docs/44 §7.5; não é triagem CEOS)",
    },
    {
        "criterion": "project_criterion_buffer",
        "scope": "projeto",
        "rule": "distância >= 25 km do treino (quando distance_to_training_km existe)",
        "origin": "critério do projeto (HANDOFF §11.58/11.59; docs/127)",
    },
    {
        "criterion": "g2_min_30_plots",
        "scope": "projeto",
        "rule": ">= 30 parcelas independentes triadas para G2",
        "origin": "critério do projeto (docs/44 §7.5; não é requisito numérico do CEOS)",
    },
    {
        "criterion": "height_50pct",
        "scope": "projeto",
        "rule": "medida de altura em >= 50% dos indivíduos quando aplicável",
        "origin": "critério do projeto (docs/125; decisão pendente de registro formal)",
    },
]

#: Texto citado em auditorias antigas; registrado como inexistente para não ser
#: reutilizado por engano.
NONEXISTENT_CRITERIA = [
    {
        "criterion": "80-90% de cobertura de altura",
        "status": "inexistente",
        "note": "não existe no protocolo CEOS nem em critério do projeto registrado",
    },
]


def criteria_table() -> dict[str, Any]:
    """Retorna a tabela de origem dos critérios (cópia defensiva)."""
    return {
        "criteria": deepcopy(CRITERIA_ORIGINS),
        "nonexistent": deepcopy(NONEXISTENT_CRITERIA),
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
    min_distance_to_training_km: float = 25.0,
) -> pd.DataFrame:
    """Aplica a triagem separando critérios CEOS e critérios do projeto.

    Critérios CEOS (``criterion_*``) definem ``n_fail`` e ``ceos_level``.
    Critérios do projeto (``project_criterion_*``: independência e buffer de
    25 km quando a distância estiver disponível) são reportados à parte em
    ``project_n_fail`` e NÃO alteram ``ceos_level``. A exigência de >=30
    parcelas para G2 é critério do projeto (ver ``criteria_table``).

    Colunas esperadas: `plot_id`, `agb_mg_ha`, `support_area_ha`,
    `allometric_equation`, `biomass_definition`, `reference_date` ou `year`,
    `location_accuracy_m` ou `coord_decimals`, `independent` (critério do
    projeto) e opcionalmente `distance_to_training_km` (critério do projeto).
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
    ceos_criteria = [
        "criterion_metadata", "criterion_allometry", "criterion_definition",
        "criterion_area", "criterion_coords", "criterion_temporal",
    ]
    out["n_fail"] = (~out[ceos_criteria]).sum(axis=1)
    out["ceos_n_fail"] = out["n_fail"]
    critical_ok = allometry & definition & metadata
    out["ceos_level"] = np.where(
        out["n_fail"] == 0, "full",
        np.where(critical_ok & (out["n_fail"] <= 2), "conditional", "fail"),
    )

    # Critérios do projeto: separados do CEOS e reportados sem alterar ceos_level.
    out["project_criterion_independent"] = independent
    out["project_independence_checked"] = bool(require_independent)
    project_criteria = ["project_criterion_independent"]
    if "distance_to_training_km" in out.columns:
        distance = pd.to_numeric(out["distance_to_training_km"], errors="coerce")
        out["project_criterion_buffer"] = (
            distance >= float(min_distance_to_training_km)
        ).fillna(False)
        project_criteria.append("project_criterion_buffer")
    out["project_n_fail"] = (~out[project_criteria]).sum(axis=1)
    out.attrs["criteria_origins"] = criteria_table()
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


#: Checklist de triagem por fonte (R-06). Campos do CSV de elegibilidade ->
#: dimensao do protocolo CEOS. Nao substitui a triagem por parcela.
SOURCE_CHECKLIST_FIELDS: list[dict[str, str]] = [
    {"field": "parcel_support_ha", "dimension": "area",
     "rule": "area de suporte >= 0.25 ha ou upscaled declarado"},
    {"field": "spatial_accuracy", "dimension": "coords",
     "rule": "coordenadas 4-6 casas / precisao <= 30 m quando disponiveis"},
    {"field": "height_available", "dimension": "height",
     "rule": "altura medida obrigatoria para G2; criterio local >=50% quando aplicavel"},
    {"field": "wood_density_available", "dimension": "wood_density",
     "rule": "WD por especie/genero ou fonte/rank declarados"},
    {"field": "year_range", "dimension": "period",
     "rule": "periodo/ano da observacao; recorte temporal do mapa"},
    {"field": "provenance_license", "dimension": "license",
     "rule": "licenca e proveniencia documentadas"},
]


def _classify_presence(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text or text in {"nan", "-", "—"}:
        return "ausente"
    if text in {"não informado", "nao informado", "não aplicável",
                "nao aplicavel", "não aplicável", "nao aplicavel"}:
        return "nao_informado"
    if text.startswith(("não", "nao")) and "parcial" not in text:
        return "ausente"
    if "sem coordenada" in text:
        return "ausente"
    if any(token in text for token in ("a verificar", "a confirmar",
                                       "depende", "pendente", "incompleto")):
        return "verificar"
    if "parcial" in text or "máx" in text or "max." in text:
        return "parcial"
    if text.startswith("sim") or "sim (" in text or "lidar" in text:
        return "disponivel"
    return "informado"


def source_checklist(
    frame: pd.DataFrame,
    *,
    id_col: str = "source_id",
    source_col: str = "source",
) -> dict[str, Any]:
    """Checklist CEOS por fonte (R-06) a partir do CSV de elegibilidade.

    Leitura direta das colunas existentes; nao inventa dado ausente. Cada
    criterio traz ``value`` bruto e ``status`` heuristico de presenca.
    """
    missing = [c for c in (id_col, source_col,
                           *(item["field"] for item in SOURCE_CHECKLIST_FIELDS))
               if c not in frame.columns]
    if missing:
        raise ValueError(f"source_checklist: colunas ausentes {missing}")
    sources = []
    for _, row in frame.iterrows():
        checklist = {}
        for item in SOURCE_CHECKLIST_FIELDS:
            value = row[item["field"]]
            checklist[item["dimension"]] = {
                "field": item["field"],
                "value": "" if value is None else str(value),
                "status": _classify_presence(value),
                "rule": item["rule"],
            }
        sources.append({
            "source_id": str(row[id_col]),
            "source": str(row[source_col]),
            "status": str(row.get("status", "")),
            "eligibility": str(row.get("eligibility", "")),
            "recommended_role": str(row.get("recommended_role", "")),
            "blockers": str(row.get("blockers", "")),
            "checklist": checklist,
        })
    return {
        "protocol": "ceos_source_checklist_v1",
        "criteria": deepcopy(SOURCE_CHECKLIST_FIELDS),
        "n_sources": len(sources),
        "sources": sources,
    }
