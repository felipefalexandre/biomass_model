"""Converte o target consolidado em observacoes canonicas e amostra estratificada.

O target por UA (`targets.py`) e uma tabela de analise; o extrator de features
(`observation_features.py`) consome o esquema canonico de observacoes. Este
modulo faz a ponte sem duplicar logica:

- `target_to_observations`: mapeia UA -> observacao (campo, licenca, data,
  incerteza de equacao e flags de suporte);
- `sample_target`: amostra estratificada reproduzivel por bioma/grupo/tier;
- o Tier A (pixel 30 m) entra como `validation`; o Tier B como `training`,
  coerente com o plano de dois estagios (docs/62).

Nao inventa data: quando so o ano e conhecido, usa 1 de janeiro e registra
`reference_date_year_only` em `quality_flags`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from shapely.geometry import Point

from .agb_total import harmonize_frame, plausibility_qa
from .inventory.schema import normalize_observations
from .stratification import classify_fitofisionomia
from .support import spatial_summary

CITATION = "SFB. Painel de Biomassa e Carbono (IFN), CC BY."
LICENSE = "CC BY"


def _fitofisionomia_group(name: Any, mapbiomas_class: Any) -> str:
    try:
        code = int(mapbiomas_class) if pd.notna(mapbiomas_class) else None
    except (TypeError, ValueError):
        code = None
    try:
        mapped = classify_fitofisionomia(str(name), code)
        return str(mapped.get("fitofisionomia_group") or "unknown")
    except Exception:
        return "unknown"


def _location_accuracy_m(precision: Any) -> float:
    """Meia-celula da coordenada publicada (556,6 m para 2 casas)."""
    try:
        decimals = int(precision)
    except (TypeError, ValueError):
        return float("nan")
    return 55660.0 / (10 ** max(decimals, 0))


def _opt_text(row: Any, name: str) -> str:
    value = getattr(row, name, None)
    if value is None:
        return ""
    if isinstance(value, float) and np.isnan(value):
        return ""
    return str(value).strip()


def _opt_float(row: Any, name: str) -> float:
    value = getattr(row, name, None)
    try:
        out = float(value)
    except (TypeError, ValueError):
        return float("nan")
    return out if np.isfinite(out) else float("nan")


def target_to_observations(
    target: pd.DataFrame | str | Path,
    *,
    woody_fallback: str = "exclude",
) -> pd.DataFrame:
    """Converte a tabela de target (1 linha por UA) no esquema canônico.

    O alvo canônico ``agb_mg_ha`` é AGB total quando a classe MapBiomas permite
    harmonização; a lenhosa é preservada em ``agb_woody_mg_ha`` e o
    método/qualidade/fonte em ``agb_total_*``. Cada linha registra
    ``agb_target_definition``:

    - ``total_v1``: harmonização total disponível;
    - ``woody_fallback``: fallback para AGB lenhosa (motivo em
      ``agb_fallback_reason``: ``mapbiomas_class_missing``, ``unknown_class`` ou
      ``agb_total_missing``).

    Política de mistura: ``woody_fallback="exclude"`` (default) remove linhas
    ``woody_fallback`` e as lista em ``df.attrs["excluded_woody_fallback"]``;
    ``woody_fallback="allow"`` é opt-in explícito e mantém a mistura marcada.
    Metadados não são inventados: sem equação por UA registra
    ``median_of_<n>_equations``; sem definição de biomassa, ``not_recorded``.
    """
    if woody_fallback not in {"exclude", "allow"}:
        raise ValueError(
            "woody_fallback deve ser 'exclude' (default) ou 'allow'"
        )
    if not isinstance(target, pd.DataFrame):
        target = pd.read_csv(target)
    required = {"ua", "lon", "lat", "ano", "agb_mg_ha", "bioma", "fitofisionomia"}
    missing = sorted(required - set(target.columns))
    if missing:
        raise ValueError(f"target sem colunas obrigatorias: {missing}")

    frame = target.copy()
    input_had_total = "agb_total_mg_ha" in frame.columns
    if "mapbiomas_class" not in frame.columns and "classe_mapbiomas" in frame.columns:
        frame["mapbiomas_class"] = frame["classe_mapbiomas"]
    if "agb_total_mg_ha" not in frame.columns and "mapbiomas_class" in frame.columns:
        frame = harmonize_frame(
            frame, class_col="mapbiomas_class", woody_col="agb_mg_ha",
        )
    class_column_present = "mapbiomas_class" in frame.columns

    rows: list[dict[str, Any]] = []
    excluded_fallbacks: list[dict[str, Any]] = []
    for row in frame.itertuples(index=False):
        year = int(row.ano) if pd.notna(row.ano) else None
        reference_date = f"{year}-01-01" if year else ""
        tier = str(getattr(row, "tier", "") or "")
        support = str(getattr(row, "suporte", "") or "")
        agb_woody = float(row.agb_mg_ha)
        agb_total = _opt_float(row, "agb_total_mg_ha")
        agb_total_available = bool(np.isfinite(agb_total))
        agb = agb_total if agb_total_available else agb_woody
        class_value = (
            _opt_float(row, "mapbiomas_class") if class_column_present else float("nan")
        )
        if agb_total_available:
            target_definition = "total_v1"
            fallback_reason = ""
        else:
            target_definition = "woody_fallback"
            if not class_column_present or not np.isfinite(class_value):
                fallback_reason = "mapbiomas_class_missing"
            elif input_had_total:
                fallback_reason = "agb_total_missing"
            else:
                fallback_reason = "unknown_class"
            if woody_fallback == "exclude":
                excluded_fallbacks.append({
                    "observation_id": f"target:{row.ua}",
                    "ua": str(row.ua),
                    "reason": fallback_reason,
                    "agb_mg_ha": agb,
                    "agb_woody_mg_ha": agb_woody,
                })
                continue
        agb_min = float(getattr(row, "agb_min_mg_ha", np.nan))
        agb_max = float(getattr(row, "agb_max_mg_ha", np.nan))
        half_range = (
            (agb_max - agb_min) / 2.0
            if np.isfinite(agb_min) and np.isfinite(agb_max) else np.nan
        )
        accuracy = _location_accuracy_m(getattr(row, "precisao_decimais", np.nan))
        area_ha = float(getattr(row, "area_pegada_ha", np.nan))
        spatial = spatial_summary(
            "plot", location_accuracy_m=accuracy, support_area_ha=area_ha,
        )
        spatial_value = (
            spatial["spatial_use_30m"] if tier == "A"
            else spatial["spatial_use_1km"]
        )
        flags = [f"target_tier_{tier}", f"suporte_{support}",
                 f"coord_accuracy_{accuracy:.1f}m" if np.isfinite(accuracy)
                 else "coord_accuracy_ausente",
                 f"spatial_use_30m_{spatial['spatial_use_30m']}",
                 f"spatial_use_1km_{spatial['spatial_use_1km']}"]
        if tier == "B":
            flags.append("upscaled_to_1km")
        if year:
            flags.append("reference_date_year_only")
        spread = getattr(row, "spread_razao", np.nan)
        if pd.notna(spread):
            flags.append(f"spread_razao_{float(spread):.1f}")
        if not agb_total_available:
            flags.append("agb_total_unavailable_using_woody")
            flags.append(f"woody_fallback_{fallback_reason}")

        equation = _opt_text(row, "allometric_equation")
        if not equation:
            n_eq = _opt_float(row, "n_equacoes")
            if np.isfinite(n_eq) and n_eq >= 1:
                equation = f"median_of_{int(n_eq)}_equations"
                flags.append("allometric_equation_from_n_equacoes")
            else:
                equation = "not_recorded"
                flags.append("allometric_equation_missing")
        definition = _opt_text(row, "biomass_definition")
        if not definition:
            definition = "not_recorded"
            flags.append("biomass_definition_incomplete")
        source = str(getattr(row, "source", "IFN/SFB"))
        total_method = _opt_text(row, "agb_total_method")
        method = total_method or "ifn_target_consolidado"
        tree_reproducible = _opt_text(row, "tree_reproducible")
        if not tree_reproducible:
            tree_reproducible = "false" if "ifn" in source.lower() else "not_recorded"

        rows.append({
            "observation_id": f"target:{row.ua}",
            "site": str(row.ua),
            "source": source,
            "source_version": str(getattr(row, "source_version", "")),
            "observation_type": "field",
            "reference_date": reference_date,
            "geometry_wkt": Point(float(row.lon), float(row.lat)).wkt,
            "crs": "EPSG:4326",
            "lon": float(row.lon),
            "lat": float(row.lat),
            "location_accuracy_m": accuracy,
            "support_area_ha": area_ha,
            "biome": str(row.bioma),
            "fitofisionomia": str(row.fitofisionomia),
            "fitofisionomia_group": _fitofisionomia_group(
                row.fitofisionomia,
                class_value if np.isfinite(class_value)
                else getattr(row, "classe_mapbiomas", np.nan),
            ),
            "mapbiomas_class": (
                class_value if np.isfinite(class_value)
                else getattr(row, "classe_mapbiomas", np.nan)
            ),
            "agb_mg_ha": agb,
            "agb_uncertainty_mg_ha": half_range,
            "uncertainty_type": "half_range_equations",
            "uncertainty_components": (
                f"equation_half_range={half_range:.3f};"
                f"position={accuracy:.1f};model=na;"
                "within_pixel_sampling=na;harmonization=na"
            ),
            "biomass_definition": definition,
            "method": method,
            "allometric_equation": equation,
            "quality_flags": ";".join(flags),
            "license": LICENSE,
            "citation": CITATION,
            "model_status": "validation" if tier == "A" else "training",
            "independent": "false",
            "evidence_tier": "T1",
            "fit_for_use": "target;validation",
            "support_type": "plot",
            "spatial_use": spatial_value,
            "notes": (
                f"target consolidado; tier={tier}; suporte={support}; "
                f"target_estimator={_opt_text(row, 'target_estimator') or 'not_recorded'}"
            ),
            "agb_total_mg_ha": agb_total,
            "agb_total_uncertainty_mg_ha": _opt_float(
                row, "agb_total_uncertainty_mg_ha"
            ),
            "agb_woody_mg_ha": agb_woody,
            "agb_nonwoody_mg_ha": _opt_float(row, "agb_nonwoody_mg_ha"),
            "agb_total_method": total_method,
            "agb_total_quality": _opt_text(row, "agb_total_quality"),
            "agb_total_source": _opt_text(row, "agb_total_source"),
            "tree_reproducible": tree_reproducible,
            "agb_target_definition": target_definition,
            "agb_fallback_reason": fallback_reason,
        })
    if not rows:
        reasons: dict[str, int] = {}
        for item in excluded_fallbacks:
            reasons[item["reason"]] = reasons.get(item["reason"], 0) + 1
        raise ValueError(
            "nenhuma observação com alvo total disponível; linhas woody_fallback "
            f"excluídas={len(excluded_fallbacks)} por motivo {reasons}. "
            "Use woody_fallback='allow' explicitamente se quiser misturar."
        )
    frame_out = pd.DataFrame(rows)
    frame_out, _ = plausibility_qa(frame_out, value_col="agb_mg_ha")
    out = normalize_observations(frame_out)
    out.attrs["target_version"] = "agb_target_v1"
    out.attrs["woody_fallback_policy"] = woody_fallback
    out.attrs["excluded_woody_fallback"] = excluded_fallbacks
    return out


def sample_target(
    target: pd.DataFrame,
    n: int,
    *,
    tier: str | None = None,
    by: Sequence[str] = ("bioma", "fitofisionomia_group"),
    seed: int = 42,
    min_per_stratum: int = 1,
) -> pd.DataFrame:
    """Amostra estratificada reproduzivel, com alocacao proporcional."""
    frame = target.copy()
    if tier:
        wanted = {t.strip().upper() for t in str(tier).split(",") if t.strip()}
        frame = frame[frame["tier"].astype(str).str.upper().isin(wanted)].copy()
    if frame.empty:
        raise ValueError("filtro de tier nao deixou nenhuma UA")
    if "fitofisionomia_group" not in frame.columns and "fitofisionomia" in frame.columns:
        classes = frame["classe_mapbiomas"] if "classe_mapbiomas" in frame else [None] * len(frame)
        frame["fitofisionomia_group"] = [
            _fitofisionomia_group(name, code)
            for name, code in zip(frame["fitofisionomia"], classes)
        ]
    keys = [c for c in by if c in frame.columns]
    if not keys:
        keys = ["bioma"]
    frame["_stratum"] = frame[keys].astype(str).agg(" | ".join, axis=1)
    sizes = frame.groupby("_stratum").size()
    total = int(sizes.sum())
    if n >= total:
        return frame.drop(columns="_stratum").sample(frac=1.0, random_state=seed)

    raw = sizes / total * n
    alloc = np.floor(raw).astype(int).clip(lower=min_per_stratum)
    fractions = (raw - np.floor(raw)).sort_values(ascending=False)
    order = list(fractions.index)
    while int(alloc.sum()) < n:
        for key in order:
            if int(alloc.sum()) >= n:
                break
            if alloc[key] < sizes[key]:
                alloc[key] += 1
    while int(alloc.sum()) > n:
        candidates = alloc[alloc > min_per_stratum].sort_values(ascending=False)
        if candidates.empty:
            break
        alloc[candidates.index[0]] -= 1

    rng = np.random.default_rng(seed)
    parts = []
    for key, group in frame.groupby("_stratum"):
        take = min(int(alloc.get(key, min_per_stratum)), len(group))
        idx = rng.choice(group.index.to_numpy(), size=take, replace=False)
        parts.append(frame.loc[idx])
    sampled = pd.concat(parts, ignore_index=True)
    return sampled.drop(columns="_stratum").sample(frac=1.0, random_state=seed)


def write_observations(
    observations: pd.DataFrame,
    out_csv: str | Path,
    *,
    report_path: str | Path | None = None,
    params: dict[str, Any] | None = None,
    allow_woody_fallback: bool = False,
    target_version: str | None = None,
) -> dict[str, Any]:
    definition_counts: dict[str, int] = {}
    n_fallback = 0
    if "agb_target_definition" in observations.columns:
        definitions = observations["agb_target_definition"].astype(str).str.strip()
        definition_counts = {
            str(k): int(v) for k, v in definitions.value_counts().items()
        }
        n_fallback = int((definitions == "woody_fallback").sum())
    if n_fallback and not allow_woody_fallback:
        raise ValueError(
            f"write_observations: {n_fallback} observações com alvo "
            "woody_fallback; use woody_fallback='exclude' em "
            "target_to_observations ou opt-in explícito allow_woody_fallback=True"
        )
    excluded_fallback = list(observations.attrs.get("excluded_woody_fallback", []))
    resolved_target_version = (
        target_version
        or observations.attrs.get("target_version")
        or "agb_target_v1"
    )
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    observations.to_csv(out_csv, index=False, encoding="utf-8")
    digest = hashlib.sha256(out_csv.read_bytes()).hexdigest()
    report = {
        "rows": int(len(observations)),
        "path": str(out_csv),
        "sha256": digest,
        "by_tier": {},
        "by_biome": {
            str(k): int(v) for k, v in observations["biome"].value_counts().items()
        },
        "by_fitofisionomia_group": {
            str(k): int(v)
            for k, v in observations["fitofisionomia_group"].value_counts().items()
        },
        "by_model_status": {
            str(k): int(v)
            for k, v in observations["model_status"].value_counts().items()
        },
        "params": params or {},
        "target": {
            "version": str(resolved_target_version),
            "definitions": definition_counts,
            "n_woody_fallback": n_fallback,
            "woody_fallback_allowed": bool(allow_woody_fallback and n_fallback > 0),
            "woody_fallback_policy": str(
                observations.attrs.get("woody_fallback_policy", "unknown")
            ),
            "excluded_woody_fallback": excluded_fallback,
        },
    }
    if "agb_mg_ha" in observations.columns:
        _, qa = plausibility_qa(observations, value_col="agb_mg_ha")
        report["plausibility"] = qa
    if "quality_flags" in observations:
        tiers = observations["quality_flags"].astype(str).str.extract(
            r"target_tier_([A-Z])", expand=False
        )
        report["by_tier"] = {str(k): int(v) for k, v in tiers.value_counts().items()}
    report["artifacts"] = {
        "csv": {"path": str(out_csv), "sha256": digest},
    }
    if report_path is not None:
        Path(report_path).write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        report["manifest"] = str(report_path)
        report["artifacts"]["manifest"] = {
            "path": str(report_path),
            "sha256": hashlib.sha256(Path(report_path).read_bytes()).hexdigest(),
        }
    return report
