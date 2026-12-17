"""Passo 17 — aquisição/ingestão da fonte pós-2017 I20 (AFEX, Cunha et al. 2021).

Baixa/valida o pacote público NERC EIDC (OGL v3, DOI
10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3), ingere árvore-a-árvore sob
tree_source_v1/R-16 e grava:

- data/reference/validation/afex_2021_source_checklist_v1.json
- data/reference/validation/afex_2021_observations_v1.csv
- data/reference/validation/afex_2021_ingest_v1.json

Arvore CSV derivado fica em data/processed/ (ignorado) com hash no relatório.
Sem coordenadas de parcela e sem altura total -> não elegível G2/D-T25;
não sobrescreve artefatos anteriores; não promove/fecha G2.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.inventory.afex import (
    CITATION,
    DATA_URL,
    DOI,
    LICENSE,
    N_PLOTS_AFEX,
    PLOT_AREA_HA,
    SOURCE,
    SOURCE_VERSION,
    TREE_FILE,
    TREE_ZIP_SHA256,
    TREATMENTS_URL,
    build_afex_observations,
    prepare_afex_frame,
)
from biomass_model.validation.ceos import screen_reference_plots, source_checklist

RAW_DIR = Path("data/raw/inventarios/afex_2021")
RAW_ZIP = RAW_DIR / "afex_tree_census.zip"
TREE_CSV = RAW_DIR / "afex_tree_census" / "data" / TREE_FILE
TREATMENTS_CSV = RAW_DIR / "AFEX2.0_Treatments.csv"
PROCESSED = Path("data/processed/afex_2021")
REF = Path("data/reference/validation")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, out: Path) -> bytes:
    out.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "biomass-model/0.1"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    out.write_bytes(data)
    return data


def _ensure_raw() -> tuple[bool, bool]:
    downloaded_zip = False
    if not RAW_ZIP.exists():
        _download(DATA_URL, RAW_ZIP)
        downloaded_zip = True
    if _sha256(RAW_ZIP) != TREE_ZIP_SHA256:
        raise SystemExit(f"SHA-256 do zip AFEX nao confere: {_sha256(RAW_ZIP)}")
    if not TREE_CSV.exists():
        with zipfile.ZipFile(RAW_ZIP) as archive:
            target = RAW_DIR / "afex_tree_census"
            target.mkdir(parents=True, exist_ok=True)
            archive.extractall(target)
    downloaded_treat = False
    if not TREATMENTS_CSV.exists():
        _download(TREATMENTS_URL, TREATMENTS_CSV)
        downloaded_treat = True
    return downloaded_zip, downloaded_treat


def _checklist_entry() -> dict:
    frame = pd.DataFrame([{
        "source_id": "I20",
        "source": "Cunha2021_AFEX",
        "status": "ingerido_parcial_sem_coordenadas",
        "eligibility": "requer_investigacao",
        "recommended_role": "equation/alometria e contexto; nao elegivel G2 espacial "
                            "sem coordenadas e decisao sobre fertilizacao",
        "blockers": "sem coordenadas de parcela no deposito publico; sem altura total; "
                    "experimento de fertilizacao 32 parcelas/4 blocos/8 tratamentos",
        "parcel_support_ha": "0.25 ha (32 parcelas 50x50 m)",
        "spatial_accuracy": "sem coordenadas de parcela no deposito publico; apenas "
                            "Block/Plot/PlotID e bbox do sitio (PDF: ~02o24'S 59o52'W)",
        "height_available": "ausente (MH = altura de medicao/POM, nao altura total); "
                            "AGB Chave 2005 moist DAP apenas",
        "wood_density_available": "sim por lookup GWDD especie>genero>global; nao usada "
                                  "na AGB primaria Chave 2005 moist",
        "year_range": "2017-2019 (censo 3 em 2019-05-07..14)",
        "provenance_license": "OGL v3 (OGL-UK-3.0); NERC EIDC "
                              "doi:10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3",
    }])
    return source_checklist(frame)


def main() -> int:
    downloaded_zip, downloaded_treat = _ensure_raw()
    tree_sha = _sha256(TREE_CSV)
    treatments = pd.read_csv(TREATMENTS_CSV, encoding="utf-8-sig")
    raw = pd.read_csv(TREE_CSV, sep=";", encoding="latin-1")
    prepared = prepare_afex_frame(raw, treatments=treatments)
    result = build_afex_observations(prepared, tree_file_sha256=tree_sha)
    observations = result["observations"]
    trees = result["trees"]
    summary = result["summary"]

    PROCESSED.mkdir(parents=True, exist_ok=True)
    REF.mkdir(parents=True, exist_ok=True)
    trees_csv = PROCESSED / "afex_2021_trees_v1.csv"
    tree_cols = [
        "plot_id", "block", "tree_id", "family", "species", "treatment",
        "area_ha", "reference_date", "dap_cm", "wd_g_cm3", "wd_rank", "obs_code",
        "alive", "agb_mg", "agb_status", "equation_id", "equation_reference",
    ]
    trees[[c for c in tree_cols if c in trees.columns]].to_csv(
        trees_csv, index=False, encoding="utf-8"
    )
    obs_csv = REF / "afex_2021_observations_v1.csv"
    observations.to_csv(obs_csv, index=False, encoding="utf-8")

    checklist = _checklist_entry()
    checklist_path = REF / "afex_2021_source_checklist_v1.json"
    checklist_payload = {
        "schema_version": "afex_2021_source_checklist_v1",
        "protocol": checklist["protocol"],
        "source_id": "I20",
        "source": SOURCE,
        "acquisition": {
            "doi": DOI,
            "license": LICENSE,
            "citation": CITATION,
            "data_url": DATA_URL,
            "treatments_url": TREATMENTS_URL,
            "raw_zip": {
                "path": RAW_ZIP.as_posix(),
                "bytes": int(RAW_ZIP.stat().st_size),
                "sha256": _sha256(RAW_ZIP),
                "sha256_expected": TREE_ZIP_SHA256,
                "downloaded_this_run": bool(downloaded_zip),
            },
            "tree_csv": {
                "path": TREE_CSV.as_posix(),
                "bytes": int(TREE_CSV.stat().st_size),
                "sha256": tree_sha,
            },
            "treatments_csv": {
                "path": TREATMENTS_CSV.as_posix(),
                "bytes": int(TREATMENTS_CSV.stat().st_size),
                "sha256": _sha256(TREATMENTS_CSV),
                "downloaded_this_run": bool(downloaded_treat),
            },
        },
        "source_checklist": checklist,
    }
    checklist_path.write_text(
        json.dumps(checklist_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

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
        pd.DataFrame(ceos_rows), map_year=2019, require_independent=True
    )
    ceos_summary = {
        "map_year": 2019,
        "temporal_checked": True,
        "by_level": screened["ceos_level"].value_counts().to_dict(),
        "n_fail_distribution": screened["n_fail"].value_counts().sort_index()
        .astype(int).to_dict(),
        "criteria_pass_counts": {
            c: int(screened[c].fillna(False).astype(bool).sum())
            for c in (
                "criterion_metadata", "criterion_allometry",
                "criterion_definition", "criterion_area",
                "criterion_coords", "criterion_temporal",
            )
        },
        "note": "sem coordenadas de parcela -> criterion_coords falha em todas as "
                "32 parcelas (conditional); area 0.25 ha passa; nao elegivel "
                "D-T25/G2 espacial sem coords e decisao sobre fertilizacao",
    }

    ingest_path = REF / "afex_2021_ingest_v1.json"
    ingest_payload = {
        "schema_version": "afex_2021_ingest_v1",
        "date": "2026-12-17",
        "ticket": "R-06/I20 (Passo 17)",
        "source": SOURCE,
        "source_version": SOURCE_VERSION,
        "doi": DOI,
        "license": LICENSE,
        "citation": CITATION,
        "raw_file": {
            "path": TREE_CSV.as_posix(),
            "sha256": tree_sha,
            "zip_sha256": _sha256(RAW_ZIP),
            "treatments_csv_sha256": _sha256(TREATMENTS_CSV),
        },
        "tree_source_v1": result["metadata"],
        "tree_reproducible": bool(result["metadata"]["tree_reproducible"]),
        "summary": summary,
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
            "NERC EIDC OGL v3; 32 parcelas 50x50 m (0,25 ha) em 4 blocos; "
            "experimento de fertilizacao com 8 tratamentos (4 blocos x 8)",
            "pacote publico nao contem lat/lon por parcela; apenas Block/Plot/PlotID; "
            "PDF de suporte da apenas ~02o24'S 59o52'W como centro do sitio; "
            "nao inventar coordenada",
            "sem altura total de arvore (colunas MH sao altura de medicao/POM); "
            "AGB primaria Chave 2005 moist (DAP apenas) no censo 3 (2019)",
            "individuos vivos (OBS diferente de death/lost/pendent) com DBH>=10 cm; "
            "mortos/perdidos excluidos; area 0,25 ha por parcela",
            "WD lookup GWDD especie>genero>global para auditoria; nao usada na "
            "Chave 2005 moist",
            "elegibilidade G2/D-T25: NAO elegivel agora (sem coordenadas); mesmo "
            "com coords, decisao explicita necessaria sobre desenho de fertilizacao "
            "(32 parcelas experimentais, 4 blocos, controle n=4; pseudorreplicacao "
            "espacial dentro de um sitio) antes de contar para >=30 parcelas "
            "independentes por bioma/estrato",
        ],
        "g2_decision": {
            "status": "g2_continua_draft",
            "g2_closed": False,
            "reason": "I20 AFEX adquirido/ingerido (tree_reproducible=true) mas sem "
                      "coordenadas de parcela e experimento de fertilizacao; nao "
                      "conta para D-T25 sem coords e decisao de desenho",
            "blocker_owner": "ciencia/dados",
            "blocker_deadline": "2027-01-31",
            "next_action": "solicitar coordenadas oficiais das 32 parcelas aos "
                           "autores/EIDC e decisao sobre uso de parcelas "
                           "fertilizadas; I22 PSM-01/02/03 segue pendente de coords",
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
        "raw": {"zip_sha256": _sha256(RAW_ZIP), "tree_csv_sha256": tree_sha,
                "tree_csv_bytes": int(TREE_CSV.stat().st_size),
                "treatments_sha256": _sha256(TREATMENTS_CSV)},
        "tree_reproducible": bool(result["metadata"]["tree_reproducible"]),
        "summary": {
            "n_records": summary["n_records"],
            "n_valid": summary["n_valid"],
            "n_invalid": summary["n_invalid"],
            "n_plots": summary["n_plots"],
            "wd_rank_counts": summary["wd_rank_counts"],
            "agb_min_p50_max": [
                float(min(r["agb_mg_ha"] for r in summary["plots"])),
                float(np.median([r["agb_mg_ha"] for r in summary["plots"]])),
                float(max(r["agb_mg_ha"] for r in summary["plots"])),
            ],
            "treatment_counts": summary["treatment_counts"],
        },
        "ceos_check": ceos_summary,
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
