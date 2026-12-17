"""Passo 16 — aquisição e ingestão canônica da fonte I22 (Beltrán-Alemán 2021).

Baixa (se ausente) o xlsx público do Mendeley Data (CC BY 4.0, DOI
10.17632/x7nrbr98yt.1), confere o SHA-256 contra o metadado do depósito,
ingere árvore-a-árvore sob tree_source_v1/R-16 e grava:

- data/reference/validation/beltran_aleman_2021_source_checklist_v1.json
- data/reference/validation/beltran_aleman_2021_observations_v1.csv
- data/reference/validation/beltran_aleman_2021_ingest_v1.json

Arvore CSV derivado fica em data/processed/ (ignorado) com hash no relatório.
Não sobrescreve artefatos do Passo 15; não promove nem fecha G2.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.inventory.beltran_aleman import (
    CITATION,
    DOI,
    DOWNLOAD_URL,
    FOREST_TYPES,
    LICENSE,
    SOURCE,
    SOURCE_VERSION,
    TREE_FILE,
    TREE_SHA256,
    build_beltran_aleman,
    prepare_beltran_frame,
)
from biomass_model.validation.ceos import screen_reference_plots, source_checklist

RAW = Path("data/raw/inventarios/beltran_aleman_2021") / TREE_FILE
PROCESSED = Path("data/processed/beltran_aleman_2021")
REF = Path("data/reference/validation")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ensure_raw() -> tuple[Path, bool]:
    if RAW.exists():
        return RAW, False
    RAW.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        DOWNLOAD_URL, headers={"User-Agent": "biomass-model/0.1"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    RAW.write_bytes(data)
    return RAW, True


def _checklist_entry() -> dict:
    frame = pd.DataFrame([{
        "source_id": "I22",
        "source": "BeltranAleman2021",
        "status": "ingerido_parcial_sem_coordenadas",
        "eligibility": "requer_investigacao",
        "recommended_role": "equation/alometria e contexto; nao elegivel G2 espacial sem coords",
        "blockers": "sem coordenadas de parcela no deposito publico; apenas 3 parcelas "
                    "(PSM-03 0.192 ha <0.25 ha); altura medida em 341/722",
        "parcel_support_ha": "0.530 ha (PSM-01), 0.334 ha (PSM-02), 0.192 ha (PSM-03)",
        "spatial_accuracy": "sem coordenadas de parcela no deposito publico; apenas "
                            "forest_type e altitude; coords PSM-01/02/03 via ForestPlots/autores",
        "height_available": "parcial (341/722 arvores medidas em 2018; 0 palmeiras; "
                            "nao usada na AGB primaria Chave 2005 moist)",
        "wood_density_available": "sim por lookup GWDD especie>genero>global; arvores "
                                  "majoritariamente Indet -> global 0.613; nao usada na "
                                  "AGB primaria Chave 2005 moist",
        "year_range": "2016-2018 (censo 3 em 2018-05-23/24)",
        "provenance_license": "CC BY 4.0; Mendeley Data doi:10.17632/x7nrbr98yt.1",
    }])
    return source_checklist(frame)


def main() -> int:
    raw_path, downloaded = _ensure_raw()
    raw_sha = _sha256(raw_path)
    if raw_sha != TREE_SHA256:
        raise SystemExit(
            f"SHA-256 do xlsx nao confere: {raw_sha} != {TREE_SHA256}"
        )
    raw = pd.read_excel(raw_path, sheet_name="Mendeley_Mocidade")
    prepared = prepare_beltran_frame(raw)
    result = build_beltran_aleman(prepared, tree_file_sha256=raw_sha)
    observations = result["observations"]
    trees = result["trees"]
    summary = result["summary"]

    PROCESSED.mkdir(parents=True, exist_ok=True)
    REF.mkdir(parents=True, exist_ok=True)
    trees_csv = PROCESSED / "beltran_aleman_2021_trees_v1.csv"
    tree_cols = [
        "plot_id", "tree_id", "taxonomic_group", "family", "species",
        "forest_type", "area_ha", "altitude_m", "soil_class",
        "flooding_periodicity", "census_3_date", "dap_cm", "height_m",
        "wd_g_cm3", "wd_rank", "agb_mg", "agb_status", "equation_id",
        "equation_reference",
    ]
    trees[[c for c in tree_cols if c in trees.columns]].to_csv(
        trees_csv, index=False, encoding="utf-8"
    )
    obs_csv = REF / "beltran_aleman_2021_observations_v1.csv"
    observations.to_csv(obs_csv, index=False, encoding="utf-8")

    checklist = _checklist_entry()
    checklist_path = REF / "beltran_aleman_2021_source_checklist_v1.json"
    checklist_payload = {
        "schema_version": "beltran_aleman_2021_source_checklist_v1",
        "protocol": checklist["protocol"],
        "source_id": "I22",
        "source": SOURCE,
        "acquisition": {
            "doi": DOI,
            "license": LICENSE,
            "citation": CITATION,
            "download_url": DOWNLOAD_URL,
            "raw_path": raw_path.as_posix(),
            "raw_gitignored": True,
            "downloaded_this_run": bool(downloaded),
            "filename": TREE_FILE,
            "bytes": int(raw_path.stat().st_size),
            "sha256": raw_sha,
            "sha256_expected_from_mendeley": TREE_SHA256,
            "sha256_matches": raw_sha == TREE_SHA256,
            "mendeley_dataset_page": "https://data.mendeley.com/datasets/x7nrbr98yt/1",
        },
        "source_checklist": checklist,
    }
    checklist_path.write_text(
        json.dumps(checklist_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # ceos-check das 3 parcelas (sem coordenadas -> criterion_coords=False;
    # PSM-03 area 0.192 ha < 0.25 -> criterion_area=False)
    ceos_rows = []
    for _, obs in observations.iterrows():
        ceos_rows.append({
            "plot_id": obs["observation_id"],
            "agb_mg_ha": float(obs["agb_mg_ha"]),
            "support_area_ha": float(obs["support_area_ha"]),
            "allometric_equation": str(obs["allometric_equation"]),
            "biomass_definition": str(obs["biomass_definition"]),
            "reference_date": str(obs["reference_date"]),
            "independent": True,
            "location_accuracy_m": np.nan,
            "coord_decimals": np.nan,
        })
    screened = screen_reference_plots(
        pd.DataFrame(ceos_rows), map_year=2018, require_independent=True
    )
    ceos_summary = {
        "map_year": 2018,
        "temporal_checked": True,
        "by_level": screened["ceos_level"].value_counts().to_dict(),
        "rows": [
            {
                "plot_id": r["plot_id"],
                "ceos_level": r["ceos_level"],
                "n_fail": int(r["n_fail"]),
                "failed_criteria": [
                    c for c in (
                        "criterion_metadata", "criterion_allometry",
                        "criterion_definition", "criterion_area",
                        "criterion_coords", "criterion_temporal",
                    ) if not bool(r[c])
                ],
            }
            for _, r in screened.iterrows()
        ],
        "note": "sem coordenadas de parcela -> criterion_coords falha em todas; "
                "PSM-03 0.192 ha <0.25 ha -> criterion_area falha; nao elegivel "
                "D-T25/G2 espacial; source_checklist registra ausente coords",
    }

    ingest_path = REF / "beltran_aleman_2021_ingest_v1.json"
    ingest_payload = {
        "schema_version": "beltran_aleman_2021_ingest_v1",
        "date": "2026-12-17",
        "ticket": "R-06/I22 (Passo 16)",
        "source": SOURCE,
        "source_version": SOURCE_VERSION,
        "doi": DOI,
        "license": LICENSE,
        "citation": CITATION,
        "raw_file": {
            "path": raw_path.as_posix(),
            "bytes": int(raw_path.stat().st_size),
            "sha256": raw_sha,
            "sha256_matches_mendeley": raw_sha == TREE_SHA256,
        },
        "tree_source_v1": result["metadata"],
        "tree_reproducible": bool(result["metadata"]["tree_reproducible"]),
        "forest_types": FOREST_TYPES,
        "summary": {
            **summary,
            "n_plots_full": int(summary["n_plots"]),
        },
        "ceos_check": ceos_summary,
        "canonical_observations": {
            "path": obs_csv.as_posix(),
            "sha256": _sha256(obs_csv),
            "rows": int(len(observations)),
            "spatial_use": "no_location",
            "coordinates_available": False,
        },
        "derived_trees_csv": {
            "path": trees_csv.as_posix(),
            "sha256": _sha256(trees_csv),
            "rows": int(len(trees)),
            "gitignored": True,
        },
        "data_quality_notes": [
            "deposito Mendeley nao contem lat/lon por parcela/transecto; somente "
            "forest_type e altitude; nao inventar coordenada",
            "3 parcelas/transecto (PSM-01 0.530 ha, PSM-02 0.334 ha, PSM-03 0.192 ha); "
            "PSM-03 abaixo de 0.25 ha",
            "722 individuos (660 arvores, 62 palmeiras); census 3 em 2018-05-23/24; "
            "676 com DAP no censo 3; 341 arvores com altura medida em 2018 (0 palmeiras)",
            "AGB primaria: Chave 2005 moist (DAP apenas) para arvores e equacao de "
            "palmeira ORNL para palmeiras; nao usar altura parcial em subconjunto",
            "WD lookup GWDD: global 680, species 21, genus 21; arvores 'Indet' -> "
            "global 0.613; nao usada na AGB primaria",
            "elegibilidade G2/D-T25: NAO elegivel (sem coordenadas; 3 parcelas; "
            "nao atinge >=30 parcelas independentes por bioma/estrato)",
        ],
        "g2_decision": {
            "status": "g2_continua_draft",
            "g2_closed": False,
            "reason": "fonte pos-2017 adquirida e ingerida como evidencia de "
                      "equacao/alometria, mas sem coordenadas de parcela e com "
                      "apenas 3 parcelas; nao atinge D-T25 (>=30 independentes "
                      "pos-2017 por bioma/estrato com coords <=30 m)",
            "blocker_owner": "ciencia/dados",
            "blocker_deadline": "2027-01-31",
            "next_action": "obter coordenadas oficiais de PSM-01/02/03 via "
                           "ForestPlots (registro) ou autores e repetir triagem; "
                           "adquirir outras fontes pos-2017 com coords",
        },
    }
    ingest_path.write_text(
        json.dumps(ingest_payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    print(json.dumps({
        "source_checklist": {"path": checklist_path.as_posix(),
                             "sha256": _sha256(checklist_path)},
        "observations": {"path": obs_csv.as_posix(), "sha256": _sha256(obs_csv),
                         "rows": int(len(observations))},
        "ingest": {"path": ingest_path.as_posix(), "sha256": _sha256(ingest_path)},
        "raw": {"path": raw_path.as_posix(), "bytes": int(raw_path.stat().st_size),
                "sha256": raw_sha},
        "tree_reproducible": bool(result["metadata"]["tree_reproducible"]),
        "summary": {
            "n_records": summary["n_records"],
            "n_valid": summary["n_valid"],
            "n_invalid": summary["n_invalid"],
            "plots": [
                {"plot_id": r["plot_id"], "area_ha": r["area_ha"],
                 "agb_mg_ha": r["agb_mg_ha"], "agb_total_mg": r["agb_total_mg"],
                 "n_trees": r["n_trees"], "n_invalid": r["n_invalid"]}
                for r in summary["plots"]
            ],
        },
        "ceos_check": ceos_summary,
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
