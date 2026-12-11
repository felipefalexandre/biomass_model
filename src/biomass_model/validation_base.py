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


def _maraca_plots(
    location_path: str | Path,
    biomass_path: str | Path,
    *,
    max_agbd: float = 500.0,
) -> pd.DataFrame:
    """Parcelas de Maraca (censo 4, 2019) com celula de 0,01 grau e trilha."""
    location = pd.read_excel(location_path)
    biomass = pd.read_excel(biomass_path)
    total_col = [c for c in biomass.columns if c.startswith("biomass_total")][0]
    biomass = biomass[["plotID", total_col]].rename(
        columns={total_col: "agb_total_mg_plot"}
    )
    frame = location.merge(biomass, on="plotID", how="inner")
    frame["agb_mg_ha"] = pd.to_numeric(
        frame["agb_total_mg_plot"], errors="coerce"
    ) * 20.0
    frame = frame[frame["agb_mg_ha"].between(0, max_agbd)].copy()
    # Grade de 0,01 grau com origem no inteiro (floor), nao arredondamento.
    frame["cell_lon"] = np.floor(frame["long_W_wgs84"] / 0.01) * 0.01
    frame["cell_lat"] = np.floor(frame["lat_N_wgs84"] / 0.01) * 0.01
    frame["cell"] = (
        frame["cell_lon"].round(2).astype(str) + "_"
        + frame["cell_lat"].round(2).astype(str)
    )
    frame["trail"] = frame["plotID"].astype(str).str.split("-").str[0]
    return frame


def maraca_cell_table(
    location_path: str | Path,
    biomass_path: str | Path,
    *,
    min_plots: int = 5,
    max_agbd: float = 500.0,
    validation_trails: tuple[str, ...] = ("L5", "L6"),
) -> pd.DataFrame:
    """Reconstroi `maraca_cells.csv` a partir dos dados brutos de Maraca.

    Regra (a mesma de `_maraca`): parcela -> celula de 0,01 grau por `floor`;
    AGBD por parcela = Mg/500 m2 x 20; parcelas acima de `max_agbd` sao
    descartadas (plausibilidade); celula entra com >=`min_plots` parcelas
    (>=0,25 ha, minimo do CEOS). `split` e definido pelas trilhas de validacao.
    """
    frame = _maraca_plots(location_path, biomass_path, max_agbd=max_agbd)
    rows = []
    for index, (cell, group) in enumerate(frame.groupby("cell"), start=1):
        if len(group) < min_plots:
            continue
        agb = group["agb_mg_ha"].astype(float)
        trails = sorted(group["trail"].unique())
        rows.append({
            "cell_id": cell,
            "n": int(len(group)),
            "agb": float(agb.mean()),
            "trails": "+".join(trails),
            "lon": float(group["long_W_wgs84"].mean()),
            "lat": float(group["lat_N_wgs84"].mean()),
            "site": f"maraca_c{index:02d}",
            "split": "validation" if any(
                t in validation_trails for t in trails) else "train",
            "agb_se": float(agb.std(ddof=1) / np.sqrt(len(agb))),
        })
    return pd.DataFrame(rows)


#: Metadados que o CSV de features nao carrega e que voltam do `maraca_canonical`.
MARACA_METADATA = (
    "source", "source_version", "observation_type", "geometry_wkt", "crs",
    "location_accuracy_m", "support_area_ha", "agb_uncertainty_mg_ha",
    "uncertainty_type", "method", "allometric_equation", "quality_flags",
    "license", "citation",
    "model_status", "notes", "biomass_definition", "independent",
    "evidence_tier", "fit_for_use", "support_type", "spatial_use",
)


def attach_maraca_metadata(
    frame: pd.DataFrame, canonical_path: str | Path,
) -> pd.DataFrame:
    """Restaura metadados de Maraca (perdidos no CSV de features) por `site`."""
    path = Path(canonical_path)
    if not path.exists():
        return frame
    canonical = pd.read_csv(path).set_index("observation_id")
    out = frame.copy()
    for column in MARACA_METADATA:
        if column not in canonical.columns:
            continue
        values = out["site"].map(canonical[column])
        if column in out.columns:
            out[column] = out[column].where(out[column].notna(), values)
        else:
            out[column] = values
    return out


def _maraca(
    location_path: str | Path,
    biomass_path: str | Path,
    *,
    min_plots: int = 5,
    max_agbd: float = 500.0,
) -> pd.DataFrame:
    """Agrega as 129 parcelas de Maraca (censo 4, 2019) em celulas de 1 km.

    Cada parcela tem 500 m2; a celula entra apenas com >=5 parcelas (>=0,25 ha),
    o minimo do CEOS para tropics. A AGBD e a media das parcelas (areas iguais).
    """
    cells = maraca_cell_table(
        location_path, biomass_path, min_plots=min_plots, max_agbd=max_agbd)
    rows = []
    for row in cells.itertuples(index=False):
        area_ha = row.n * 0.05
        rows.append({
            "observation_id": f"maraca:{row.cell_id}",
            "site": f"maraca:{row.cell_id}",
            "source": "MARACA_PPBIO",
            "source_version": "census4_2019",
            "observation_type": "field",
            "reference_date": "2019-01-01",
            "geometry_wkt": Point(row.lon, row.lat).wkt,
            "crs": "EPSG:4326",
            "lon": row.lon,
            "lat": row.lat,
            "location_accuracy_m": location_accuracy_from_decimals(6),
            "support_area_ha": area_ha,
            "biome": "Amazônia",
            "fitofisionomia": "Floresta ecotonal",
            "fitofisionomia_group": "forest",
            "mapbiomas_class": 3.0,
            "agb_mg_ha": row.agb,
            "agb_uncertainty_mg_ha": row.agb_se,
            "uncertainty_type": "se_plots",
            "biomass_definition": "aboveground woody (tree+palm)",
            "method": "field_census_C4_1km_cell",
            "allometric_equation": "Chave 2014 + Goodman 2013 (palms)",
            "quality_flags": (
                "maraca_ppbio;cell_1km;census4_2019;allometry_documented;"
                "agbd_plausibility_filtered;reference_date_year_only"
            ),
            "license": "CC BY 4.0",
            "citation": (
                "Santos et al. (2020), Mendeley Data, "
                "doi:10.17632/2j354jtddx.2"
            ),
            "model_status": "validation",
            "independent": "true",
            "evidence_tier": "T2",
            "fit_for_use": "validation",
            "support_type": "raster_cell",
            "spatial_use": "point",
            "notes": (
                f"n_plots={row.n}; area_ha={area_ha:.2f}; "
                f"cell={row.cell_id}"
            ),
        })
    result = normalize_observations(pd.DataFrame(rows))
    result["coord_decimals"] = 6
    result["allometry_in_domain"] = True
    result["spatial_use_30m"] = "aggregate"
    result["spatial_use_1km"] = "point"
    return result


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
    if "spatial_use_30m" not in frame.columns or "spatial_use_1km" not in frame.columns:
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
    maraca_location: str | Path | None = None,
    maraca_biomass: str | Path | None = None,
    maraca_min_plots: int = 5,
    map_year: int | None = None,
    out_dir: str | Path = "data/processed/validation_base",
) -> dict[str, Any]:
    frames = []
    if plos:
        frames.append(_standardize(_plos(plos), "PLOS2018"))
    if ceda:
        frames.append(_standardize(_ceda(ceda), "CEDA_MANAUS"))
    if maraca_location and maraca_biomass:
        frames.append(_standardize(
            _maraca(maraca_location, maraca_biomass,
                    min_plots=maraca_min_plots),
            "MARACA_PPBIO",
        ))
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
