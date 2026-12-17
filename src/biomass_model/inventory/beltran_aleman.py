"""Ingestão da fonte pós-2017 Beltrán-Alemán et al. (2021, Mendeley Data).

Fonte: ``Stem diameter and total tree height for estimate above-ground biomass
using different soil classes and forest types in the Serra da Mocidade National
Park, northern Brazilian Amazonia`` — Mendeley Data v1, DOI
10.17632/x7nrbr98yt.1, CC BY 4.0, arquivo ``serra_da_mocidade_v1.xlsx``
(sha256 ``e6a5fb96989ea6f428be9f76b83c8704175108fdd4cb0b368a55f48af420f8da``).

Contém 3 parcelas/transecto (PSM-01/02/03) com áreas documentadas, indivíduos
árvore/palmeira, DAP e altura (altura medida em 2018 apenas para 341 árvores)
e censos em 2016, 2017 e 2018. **Não contém coordenadas de parcela** no
depósito público (apenas tipo florestal e altitude). Portanto a ingestão é
canônica como fonte árvore-a-árvore reproduzível (R-16) com
``spatial_use='no_location'`` e **não** é elegível como validação espacial G2
(D-T25) sem coordenadas oficiais das parcelas.

AGB primária (consistente para todos os indivíduos com DAP>=10 cm no censo 3):
árvores por ``AGB_Chave_2005_moist`` (DAP apenas; não usa altura) e palmeiras
por ``AGB_palmeira_ORNL`` (equação vetada do projeto; não é Goodman). A altura
medida de 2018 é preservada para auditoria H-D e não é imputada.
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

SOURCE = "BELTRAN_ALEMAN_2021"
SOURCE_VERSION = "mendeley_v1_census3_2018"
DOI = "10.17632/x7nrbr98yt.1"
LICENSE = "CC BY 4.0"
CITATION = "Beltrán-Alemán et al. 2021, Mendeley Data, doi:10.17632/x7nrbr98yt.1"
TREE_FILE = "serra_da_mocidade_v1.xlsx"
TREE_SHA256 = "e6a5fb96989ea6f428be9f76b83c8704175108fdd4cb0b368a55f48af420f8da"
DOWNLOAD_URL = (
    "https://data.mendeley.com/public-files/datasets/x7nrbr98yt/files/"
    "4539f090-9896-42e3-919d-e87349e8f27a/file_downloaded"
)

FOREST_TYPES: dict[str, dict[str, Any]] = {
    "Open-canopy rainforest on nonflooding lowlands (Ab)+submontane (As)": {
        "plot_id": "PSM-01",
        "area_ha": 0.530,
        "fitofisionomia": "Floresta Ombrófila Aberta + Submontana (Ab+As)",
        "fitofisionomia_group": "forest",
    },
    "Contact between campinarana and rainforesf (LO)": {
        "plot_id": "PSM-02",
        "area_ha": 0.334,
        "fitofisionomia": "Área de Tensão Ecológica Campinarana-Floresta Ombrófila (LO)",
        "fitofisionomia_group": "ecotone",
    },
    "Forested+Treed shade-loving (La+Ld)": {
        "plot_id": "PSM-03",
        "area_ha": 0.192,
        "fitofisionomia": "Campinarana Florestada + Arborizada (La+Ld)",
        "fitofisionomia_group": "forest",
    },
}

REQUIRED_COLUMNS = (
    "treeID", "taxonomic_group", "family", "species", "forest_type",
    "altitude_m", "soil_class", "flooding_periodicity", "census_3_date",
    "diameter_3_cm", "height_3_m",
)


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def prepare_beltran_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Mapeia tipos florestais para parcelas/áreas e normaliza DAP/altura."""
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"planilha Beltran-Aleman sem colunas: {missing}")
    frame = raw.copy()
    unknown = sorted(
        set(frame["forest_type"].astype(str)) - set(FOREST_TYPES)
    )
    if unknown:
        raise ValueError(f"forest_type desconhecido: {unknown}")
    meta = frame["forest_type"].map(FOREST_TYPES)
    frame["plot_id"] = meta.map(lambda item: item["plot_id"])
    frame["area_ha"] = meta.map(lambda item: float(item["area_ha"]))
    frame["fitofisionomia"] = meta.map(lambda item: item["fitofisionomia"])
    frame["fitofisionomia_group"] = meta.map(
        lambda item: item["fitofisionomia_group"]
    )
    frame["tree_id"] = _numeric(frame["treeID"])
    frame["taxonomic_group"] = frame["taxonomic_group"].astype(str).str.strip().str.lower()
    frame["dap_cm"] = _numeric(frame["diameter_3_cm"])
    frame["height_m"] = _numeric(frame["height_3_m"])
    frame["census_3_date"] = pd.to_datetime(
        frame["census_3_date"], errors="coerce"
    )
    return frame


def beltrantree_source_metadata(tree_file_sha256: str) -> dict[str, Any]:
    """Metadados R-16/tree_source_v1 para a fonte (validados na ingestão)."""
    return {
        "tree_file_sha256": str(tree_file_sha256),
        "equation": {
            "name": "AGB_Chave_2005_moist (trees) + AGB_palmeira_ORNL (palms)",
            "version": "project_vetted_equations_v1",
            "executable": True,
            "source": (
                "allometry/execution.py EQUATIONS: Chave et al. 2005 moist "
                "(DAP apenas); equacao de palmeira do adaptador ORNL "
                "(nao e Goodman); ver allometry/__init__.py"
            ),
        },
        "wood_density": {
            "source": "data/reference/wood_density.csv (GWDD Zanne et al. 2009; "
                      "lookup especie>genero>global; maioria global devido a 'Indet')",
            "rank": "global",
        },
        "height_imputation": {
            "method": "sem imputacao: AGB usa Chave 2005 moist (DAP apenas) para "
                      "arvores e equacao de palmeira para palmeiras; height_3_m "
                      "(2018, 341/722 individuos) fica preservada para auditoria H-D",
        },
        "plot_aggregation_rule": (
            "soma da AGB (Mg) de arvores (DAP>=10 cm, Chave 2005 moist) e "
            "palmeiras (DAP>=10 cm, equacao de palmeira ORNL) no censo 3 "
            "(2018-05-23/24) dividida pela area da parcela em ha; individuos "
            "sem diametro no censo 3 sao excluidos"
        ),
    }


def build_beltran_aleman(
    prepared: pd.DataFrame,
    *,
    tree_file_sha256: str,
    wd_path: str | Path = WD_DEFAULT_PATH,
    min_dap_cm: float = 10.0,
) -> dict[str, Any]:
    """Executa equações vetadas, agrega por parcela e monta observações canônicas."""
    metadata = validate_tree_source_metadata(
        beltrantree_source_metadata(tree_file_sha256)
    )
    frame = enrich_wood_density(prepared, species_col="species", path=wd_path)
    trees = frame[frame["taxonomic_group"] == "tree"].copy()
    palms = frame[frame["taxonomic_group"] == "palm"].copy()
    executed_trees = execute_equation(
        trees, "AGB_Chave_2005_moist", dap_col="dap_cm", min_dap_cm=min_dap_cm,
    )
    executed_palms = execute_equation(
        palms, "AGB_palmeira_ORNL", dap_col="dap_cm", min_dap_cm=min_dap_cm,
    )
    executed = pd.concat([executed_trees, executed_palms], ignore_index=True)
    plots = aggregate_plots(
        executed, plot_col="plot_id", area_col="area_ha"
    )

    rows = []
    for _, plot in plots.iterrows():
        plot_id = str(plot["plot_id"])
        subset = executed[executed["plot_id"] == plot_id]
        first_meta = subset.iloc[0]
        dates = subset["census_3_date"].dropna()
        reference_date = (
            dates.mode().iloc[0].strftime("%Y-%m-%d")
            if len(dates) else ""
        )
        rows.append({
            "observation_id": f"beltran_aleman:{plot_id}",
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
            "fitofisionomia": str(first_meta["fitofisionomia"]),
            "fitofisionomia_group": str(first_meta["fitofisionomia_group"]),
            "mapbiomas_class": np.nan,
            "agb_mg_ha": float(plot["agb_mg_ha"]),
            "agb_uncertainty_mg_ha": np.nan,
            "uncertainty_type": "",
            "biomass_definition": "aboveground woody (tree+palm)",
            "method": "tree_level_chave2005_moist_trees_palm_eq_palms",
            "allometric_equation": (
                "AGB_Chave_2005_moist (trees); AGB_palmeira_ORNL (palms)"
            ),
            "quality_flags": (
                "coords_missing_no_plot_coordinates;not_spatial_G2_eligible_D_T25;"
                "tree_reproducible;area_known;period_2018_census3;"
                "height_measured_subset_341_of_722;wd_lookup_global_fallback;"
                "palms_equation_ornl_not_goodman"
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
                f"forest_type={first_meta['forest_type']}; "
                f"n_trees_total={int(plot['n_trees_total'])}; "
                f"n_valid={int(plot['n_trees'])}; "
                f"n_invalid={int(plot['n_invalid'])}"
            ),
        })
    observations = normalize_observations(pd.DataFrame(rows))

    wd_rank_counts = {
        str(k): int(v) for k, v in executed.get("wd_rank", pd.Series(dtype=str))
        .value_counts().items()
    }
    summary = {
        "n_records": int(len(executed)),
        "n_trees": int((executed["taxonomic_group"] == "tree").sum()),
        "n_palms": int((executed["taxonomic_group"] == "palm").sum()),
        "n_valid": int(executed["agb_mg"].notna().sum()),
        "n_invalid": int(executed["agb_mg"].isna().sum()),
        "status_counts": {
            str(k): int(v) for k, v in executed["agb_status"].value_counts().items()
        },
        "n_height_measured": int(prepared["height_m"].notna().sum()),
        "height_measured_note": "341 arvores medidas em 2018 (0 palmeiras); "
                                "nao usada na AGB primaria",
        "n_plots": int(len(plots)),
        "plot_areas_ha": {
            str(r["plot_id"]): float(r["area_ha"])
            for _, r in plots.iterrows()
        },
        "plots": plots.to_dict(orient="records"),
        "agb_total_mg": float(executed["agb_mg"].sum()),
        "wd_rank_counts": wd_rank_counts,
        "coordinates_available": False,
        "coordinates_note": "deposito publico nao traz lat/lon por parcela; "
                            "apenas forest_type/altitude; coordenadas PSM-01/02/03 "
                            "via ForestPlots (registro) ou autores",
        "period": "census 3 em 2018-05-23/24",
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
    "TREE_SHA256",
    "DOWNLOAD_URL",
    "FOREST_TYPES",
    "prepare_beltran_frame",
    "beltrantree_source_metadata",
    "build_beltran_aleman",
]
