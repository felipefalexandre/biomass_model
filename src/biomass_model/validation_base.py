"""Constroi a base de validacao independente e aplica a triagem CEOS.

Fontes disponiveis localmente:
- PLOS 2018 (AGB por sitio, Cerrado);
- CEDA/NCEO Manaus 2014 (23 parcelas de 100 x 60 m);
- ORNL SLB (AGB por sitio/ano, transectos).

Nao inclui IFN (fonte do treino) nem RAINFOR (sem area/densidade).
A base preserva o suporte nativo e marca o que falta para o CEOS.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from shapely.geometry import Point

from .inventory.adapters import load_ceda_manaus, load_plos2018
from .inventory.schema import normalize_observations
from .support import location_accuracy_from_decimals, spatial_summary
from .validation.ceos import screen_reference_plots


def _year_date(value: Any) -> str:
    import re
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    match = re.search(r"(19|20)\d{2}", str(value))
    return f"{match.group(0)}-01-01" if match else ""


def _plos(path: str | Path) -> pd.DataFrame:
    frame = load_plos2018(path, usage="validation")
    frame["reference_date"] = frame["reference_date"].map(_year_date)
    frame["biomass_definition"] = "aboveground woody"
    frame["independent"] = "true"
    frame["coord_decimals"] = 5
    frame["location_accuracy_m"] = location_accuracy_from_decimals(5)
    frame["allometric_equation"] = "PLOS site-level (ver fonte)"
    frame["quality_flags"] = frame["quality_flags"].astype(str) + (
        ";allometry_metadata_incomplete;area_unknown;reference_date_year_only"
    )
    return frame


def _ceda(path: str | Path) -> pd.DataFrame:
    frame = load_ceda_manaus(path, usage="validation")
    frame["biomass_definition"] = "aboveground woody"
    frame["independent"] = "true"
    frame["coord_decimals"] = 5
    frame["allometric_equation"] = (
        "CEDA source AGB (equacao nao detalhada no shapefile)"
    )
    frame["quality_flags"] = frame["quality_flags"].astype(str) + (
        ";allometry_metadata_incomplete"
    )
    return frame


def _ornl(agb_path: str | Path, coords_path: str | Path) -> pd.DataFrame:
    agb = pd.read_csv(agb_path)
    coords = pd.read_csv(coords_path)
    merged = agb.merge(coords[["site", "lon", "lat"]], on="site", how="inner")
    rows = []
    for _, row in merged.iterrows():
        year = int(row["year"])
        method = str(row.get("method", ""))
        rows.append({
            "observation_id": f"ornl:{row['site']}:{year}",
            "site": str(row["site"]),
            "source": "ORNL_SLB",
            "source_version": "ORNLDAAC_2007",
            "observation_type": "field",
            "reference_date": f"{year}-01-01",
            "geometry_wkt": Point(float(row["lon"]), float(row["lat"])).wkt,
            "crs": "EPSG:4326",
            "lon": float(row["lon"]),
            "lat": float(row["lat"]),
            "location_accuracy_m": location_accuracy_from_decimals(5),
            "support_area_ha": np.nan,
            "biome": "",
            "fitofisionomia": "",
            "fitofisionomia_group": "",
            "mapbiomas_class": np.nan,
            "agb_mg_ha": float(row["density_mg_ha"]),
            "agb_uncertainty_mg_ha": float(row.get("se_mg_ha", np.nan)),
            "uncertainty_type": "se_source",
            "method": method,
            "allometric_equation": method,
            "quality_flags": "ornl_ddls;area_unknown;independent",
            "license": "open NASA",
            "citation": "ORNL DAAC Sustainable Landscapes Brazil, doi:10.3334/ORNLDAAC/2007",
            "model_status": "validation",
            "notes": f"n_transects={row.get('n_transects')}; n_trees={row.get('n_trees')}",
        })
    frame = normalize_observations(pd.DataFrame(rows))
    frame["biomass_definition"] = "aboveground woody"
    frame["independent"] = "true"
    frame["coord_decimals"] = 5
    frame["allometry_in_domain"] = frame["method"].astype(str).str.contains(
        "Chave", case=False, na=False,
    )
    return frame


def _standardize(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    frame = frame.copy()
    frame["plot_id"] = frame["observation_id"]
    if "biomass_definition" not in frame.columns or frame["biomass_definition"].isna().all():
        frame["biomass_definition"] = "aboveground woody"
    if "biomass_definition" in frame.columns:
        frame["biomass_definition"] = frame["biomass_definition"].fillna(
            "aboveground woody"
        )
    if "independent" not in frame.columns:
        frame["independent"] = "true"
    if "coord_decimals" not in frame.columns:
        frame["coord_decimals"] = np.nan
    spatial = [
        spatial_summary(
            "plot",
            location_accuracy_m=row.location_accuracy_m,
            support_area_ha=row.support_area_ha,
        )
        for row in frame.itertuples(index=False)
    ]
    frame["spatial_use_30m"] = [item["spatial_use_30m"] for item in spatial]
    frame["spatial_use_1km"] = [item["spatial_use_1km"] for item in spatial]
    frame["source_group"] = source
    return frame


def build_validation_base(
    *,
    plos: str | Path | None = None,
    ceda: str | Path | None = None,
    ornl_agb: str | Path | None = None,
    ornl_coords: str | Path | None = None,
    map_year: int | None = None,
    out_dir: str | Path = "data/processed/validation_base",
) -> dict[str, Any]:
    frames = []
    if plos:
        frames.append(_standardize(_plos(plos), "PLOS2018"))
    if ceda:
        frames.append(_standardize(_ceda(ceda), "CEDA_MANAUS"))
    if ornl_agb and ornl_coords:
        frames.append(_standardize(_ornl(ornl_agb, ornl_coords), "ORNL_SLB"))
    if not frames:
        raise ValueError("informe ao menos uma fonte independente")

    combined = pd.concat(frames, ignore_index=True, sort=False)
    screened = screen_reference_plots(
        combined, map_year=map_year, plot_col="plot_id",
        require_independent=True,
    )
    # Allometria nao documentada na fonte: rebaixa full para conditional.
    incomplete = screened["quality_flags"].astype(str).str.contains(
        "allometry_metadata_incomplete"
    )
    screened.loc[incomplete & (screened["ceos_level"] == "full"),
                 "ceos_level"] = "conditional"

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    screened.to_csv(out_dir / "validation_base_all.csv", index=False,
                    encoding="utf-8")
    for level in ("full", "conditional", "fail"):
        subset = screened[screened["ceos_level"] == level]
        subset.to_csv(out_dir / f"validation_base_{level}.csv", index=False,
                      encoding="utf-8")
    usable = screened[screened["ceos_level"].isin(["full", "conditional"])]
    usable.to_csv(out_dir / "validation_base_usable.csv", index=False,
                  encoding="utf-8")

    criteria = [c for c in screened.columns if c.startswith("criterion_")]
    report = {
        "n": int(len(screened)),
        "map_year": map_year,
        "temporal_checked": bool(screened["temporal_checked"].iloc[0])
        if len(screened) else False,
        "by_source": {
            str(k): int(v) for k, v in screened["source_group"].value_counts().items()
        },
        "by_level": {
            str(k): int(v) for k, v in screened["ceos_level"].value_counts().items()
        },
        "by_source_level": {
            f"{source}|{level}": int(count)
            for (source, level), count in
            screened.groupby(["source_group", "ceos_level"]).size().items()
        },
        "criteria_pass": {
            column: int(screened[column].sum()) for column in criteria
        },
        "n_fail_distribution": {
            str(int(k)): int(v)
            for k, v in screened["n_fail"].value_counts().sort_index().items()
        },
        "stage_hint": (
            "candidato a stage 2 (>=30 full)" if
            int((screened["ceos_level"] == "full").sum()) >= 30 else
            "stage 1 (menos de 30 full ou dependente)"
        ),
        "outputs": {
            "all": str(out_dir / "validation_base_all.csv"),
            "full": str(out_dir / "validation_base_full.csv"),
            "conditional": str(out_dir / "validation_base_conditional.csv"),
            "fail": str(out_dir / "validation_base_fail.csv"),
            "usable": str(out_dir / "validation_base_usable.csv"),
        },
    }
    (out_dir / "validation_base_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report
