"""Ingestão da fonte pós-2017 AFEX (Cunha et al. 2021, NERC EIDC, OGL v3).

Fonte: ``Tree census and diameter increment in fertilised plots in the Central
Amazon, 2017-2020`` — DOI 10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3, NERC
EIDC, licença Open Government Licence v3 (OGL-UK-3.0). Arquivo bruto
``tree_census.csv`` (separado por ``;``, latin-1) dentro do pacote EIDC.

Contém 32 parcelas de 50 x 50 m (=0,25 ha) em 4 blocos (B1–B4) e 8 tratamentos
de fertilização (experimento AFEX), inventário anual 2017/2018/2019 com DBH
>10 cm, família/espécie e datas; **sem coordenadas de parcela** no depósito
público e **sem altura total de árvore** (as colunas MH são altura de medição
do POM, não altura da árvore). A ingestão canônica é árvore-a-árvore
reproduzível (R-16) com ``spatial_use='no_location'``; **não** é elegível como
validação espacial G2/D-T25 sem coordenadas, e o desenho de fertilização exige
documentação/dec isão antes de uso como validação (não é fonte validada).

AGB primária: Chave 2005 moist (DAP apenas, equação vetada do projeto) para
indivíduos vivos com DAP>=10 cm no censo 3 (2019); indivíduos mortos/perdidos
excluídos; área de parcela 0,25 ha. WD por lookup espécie>gênero>global
(GWDD) é registrada para auditoria, mas não é usada na Chave 2005 moist.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..allometry.execution import aggregate_plots, execute_equation
from ..allometry.wood_density import DEFAULT_PATH as WD_DEFAULT_PATH
from ..allometry.wood_density import enrich as enrich_wood_density
from .schema import normalize_observations
from .tree_sources import validate_tree_source_metadata

SOURCE = "AFEX_2021"
SOURCE_VERSION = "eidc_c2587e20_census3_2019"
DOI = "10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3"
LICENSE = "OGL-UK-3.0 (Open Government Licence v3)"
CITATION = (
    "Cunha et al. 2021, Tree census and diameter increment in fertilised plots "
    "in the Central Amazon, 2017-2020, NERC EIDC, "
    "doi:10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3"
)
TREE_FILE = "tree_census.csv"
TREE_ZIP_SHA256 = "7f9c9a65168a87ab4f2c3ae63491f87b19a0fcc771ba8fcf7b8036000ed7cea5"
DATA_URL = (
    "https://data-package.ceh.ac.uk/data/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3.zip"
)
TREATMENTS_URL = (
    "https://raw.githubusercontent.com/kmander7/Paper-AFEX-NPP/master/"
    "AFEX2.0_Treatments.csv"
)
PLOT_AREA_HA = 0.25  # 50 m x 50 m (supporting-documents/bands_forest_inventory.pdf)
N_PLOTS_AFEX = 32

REQUIRED_COLUMNS = (
    "TAG", "Block", "Plot", "PlotID", "DBH_3", "OBS", "Family",
    "Accepted_name", "Accepted_name.1", "Corrected names",
    "Measurement date.3",
)

DEAD_OR_LOST = {"death", "lost", "pendent"}


def _parse_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series.astype(str).str.strip(), format="%d/%m/%Y",
                          errors="coerce")


def prepare_afex_frame(
    raw: pd.DataFrame, *, treatments: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Normaliza colunas da planilha AFEX e mapeia parcela/área/data."""
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"tree_census AFEX sem colunas: {missing}")
    frame = raw.copy()
    frame["plot_id"] = frame["PlotID"].astype(str).str.strip()
    frame["block"] = frame["Block"].astype(str).str.strip()
    frame["tree_id"] = pd.to_numeric(frame["TAG"], errors="coerce")
    frame["area_ha"] = PLOT_AREA_HA
    frame["dap_cm"] = pd.to_numeric(frame["DBH_3"], errors="coerce")
    frame["obs_code"] = frame["OBS"].fillna("").astype(str).str.strip().str.lower()
    family = frame["Family"].fillna("").astype(str).str.strip()
    genus = frame["Accepted_name"].fillna("").astype(str).str.strip()
    epithet = frame["Accepted_name.1"].fillna("").astype(str).str.strip()
    corrected = frame["Corrected names"].fillna("").astype(str).str.strip()
    species = corrected.where(
        corrected != "", (genus + " " + epithet).str.strip()
    )
    species = (
        species.str.replace("_", " ", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    frame["family"] = family
    frame["species"] = species
    frame["reference_date"] = _parse_date(frame["Measurement date.3"]).dt.strftime(
        "%Y-%m-%d"
    )
    if treatments is not None and len(treatments) and "PlotID" in treatments.columns:
        t = treatments.copy()
        t["plot_id"] = t["PlotID"].astype(str).str.strip()
        col = "TRT" if "TRT" in t.columns else ("TRT" if "TRT" in t.columns else None)
        if col is None:
            col = next((c for c in t.columns if str(c).upper() == "TRT"), None)
        if col is not None:
            mapping = t.drop_duplicates("plot_id").set_index("plot_id")[col].astype(str)
            frame["treatment"] = frame["plot_id"].map(mapping).fillna("")
        else:
            frame["treatment"] = ""
    else:
        frame["treatment"] = ""
    return frame


def afex_tree_source_metadata(tree_file_sha256: str) -> dict[str, Any]:
    """Metadados R-16/tree_source_v1 para a fonte AFEX."""
    return {
        "tree_file_sha256": str(tree_file_sha256),
        "equation": {
            "name": "AGB_Chave_2005_moist (trees, all live individuals DBH>=10cm)",
            "version": "project_vetted_equations_v1",
            "executable": True,
            "source": "allometry/execution.py EQUATIONS; Chave et al. 2005 moist "
                      "(DAP apenas, equacao vetada do projeto)",
        },
        "wood_density": {
            "source": "data/reference/wood_density.csv (GWDD Zanne et al. 2009; "
                      "lookup especie>genero>global)",
            "rank": "global",
        },
        "height_imputation": {
            "method": "sem imputacao: AGB usa Chave 2005 moist (DAP apenas); "
                      "fontes nao trazem altura total de arvore (MH e altura de "
                      "medicao/POM)",
        },
        "plot_aggregation_rule": (
            "soma da AGB (Mg) de individuos vivos (OBS diferente de "
            "death/lost/pendent) com DBH>=10 cm no censo 3 (2019) dividida por "
            "0,25 ha (parcela 50x50 m); individuos sem DBH_3 ou mortos/perdidos "
            "excluidos"
        ),
    }


def build_afex_observations(
    prepared: pd.DataFrame,
    *,
    tree_file_sha256: str,
    wd_path: str | Path = WD_DEFAULT_PATH,
    min_dap_cm: float = 10.0,
) -> dict[str, Any]:
    """Executa Chave 2005 moist, agrega por parcela e monta observações canônicas."""
    metadata = validate_tree_source_metadata(
        afex_tree_source_metadata(tree_file_sha256)
    )
    frame = enrich_wood_density(prepared, species_col="species", path=wd_path)
    frame["alive"] = ~frame["obs_code"].isin(DEAD_OR_LOST)
    executed_all = execute_equation(
        frame, "AGB_Chave_2005_moist", dap_col="dap_cm",
        min_dap_cm=min_dap_cm,
    )
    # indivíduos mortos/perdidos não entram como biomassa viva
    executed_all.loc[~frame["alive"].to_numpy(), "agb_status"] = "morto_ou_perdido"
    executed_all.loc[~frame["alive"].to_numpy(), "agb_mg"] = np.nan
    executed = executed_all
    plots = aggregate_plots(
        executed, plot_col="plot_id", area_col="area_ha"
    )

    rows = []
    for _, plot in plots.iterrows():
        plot_id = str(plot["plot_id"])
        subset = executed[executed["plot_id"] == plot_id]
        first = subset.iloc[0]
        dates = subset["reference_date"].dropna().astype(str)
        reference_date = dates.mode().iloc[0] if len(dates) else ""
        rows.append({
            "observation_id": f"afex:{plot_id}",
            "site": plot_id,
            "source": SOURCE,
            "source_version": SOURCE_VERSION,
            "observation_type": "field",
            "reference_date": reference_date,
            "geometry_wkt": "",
            "crs": "",
            "lon": np.nan,
            "lat": np.nan,
            "location_accuracy_m": np.nan,
            "support_area_ha": float(plot["area_ha"]),
            "biome": "Amazônia",
            "fitofisionomia": "Floresta Ombrófila Densa de terra firme (BDFFP/AFEX)",
            "fitofisionomia_group": "forest",
            "mapbiomas_class": np.nan,
            "agb_mg_ha": float(plot["agb_mg_ha"]),
            "agb_uncertainty_mg_ha": np.nan,
            "uncertainty_type": "",
            "biomass_definition": "aboveground woody (live trees DBH>=10cm)",
            "method": "tree_level_chave2005_moist_census3_2019",
            "allometric_equation": "AGB_Chave_2005_moist",
            "quality_flags": (
                "coords_missing_no_plot_coordinates;not_spatial_G2_eligible_D_T25;"
                "tree_reproducible;area_known_0.25ha;period_2019_census3;"
                "no_height_total;WD_lookup_audit_only;fertilization_experiment_"
                "32plots_4blocks_8treatments;treatment_not_used_as_feature"
            ),
            "license": LICENSE,
            "citation": CITATION,
            "model_status": "validation",
            "independent": "true",
            "evidence_tier": "T3",
            "fit_for_use": "equation",
            "support_type": "plot",
            "spatial_use": "no_location",
            "notes": (
                f"block={first['block']}; treatment={first['treatment']}; "
                f"n_trees_total={int(plot['n_trees_total'])}; "
                f"n_valid={int(plot['n_trees'])}; "
                f"n_invalid={int(plot['n_invalid'])}; census3_2019"
            ),
        })
    observations = normalize_observations(pd.DataFrame(rows))

    wd_rank_counts = {
        str(k): int(v) for k, v in executed.get("wd_rank", pd.Series(dtype=str))
        .value_counts().items()
    }
    status_counts = {
        str(k): int(v) for k, v in executed["agb_status"].value_counts().items()
    }
    treatment_counts = (
        {str(k): int(v) for k, v in observations["notes"].str.extract(
            r"treatment=([^;]*)")[0].value_counts().items()}
        if len(observations) else {}
    )
    summary = {
        "n_records": int(len(executed)),
        "n_valid": int(executed["agb_mg"].notna().sum()),
        "n_invalid": int(executed["agb_mg"].isna().sum()),
        "status_counts": status_counts,
        "n_plots": int(len(plots)),
        "n_plots_expected_afex": N_PLOTS_AFEX,
        "plot_area_ha": PLOT_AREA_HA,
        "plots": plots.to_dict(orient="records"),
        "agb_total_mg": float(executed["agb_mg"].sum()),
        "wd_rank_counts": wd_rank_counts,
        "coordinates_available": False,
        "height_total_available": False,
        "treatment_counts": treatment_counts,
        "period": "census 3 em 2019-05-07..14 (DBH_3); censos 2017/2018/2019",
        "license": LICENSE,
        "doi": DOI,
        "tree_reproducible": bool(metadata.get("tree_reproducible")),
    }
    return {
        "metadata": metadata,
        "trees": executed,
        "plots": plots,
        "observations": observations,
        "summary": summary,
    }


__all__ = [
    "SOURCE",
    "SOURCE_VERSION",
    "DOI",
    "LICENSE",
    "CITATION",
    "TREE_FILE",
    "TREE_ZIP_SHA256",
    "DATA_URL",
    "TREATMENTS_URL",
    "PLOT_AREA_HA",
    "N_PLOTS_AFEX",
    "prepare_afex_frame",
    "afex_tree_source_metadata",
    "build_afex_observations",
]
