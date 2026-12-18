"""Dataset card experimental de ``ready_r04_v3`` (D-T62, Passo 41).

Card de dataset experimental, nao de produto MRV: 599 linhas, origem por fonte,
dominio de colunas, cobertura declarada a partir do manifesto/CSV, usos
permitidos/proibidos, licencas e limitacoes conhecidas. ``verify_dataset_card``
confere SHA-256 exatos do CSV e do manifesto e falha se divergirem.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

DATASET_CARD_SCHEMA_VERSION = "dataset_card_ready_r04_v3_v1"
READY_V3_REL = "data/processed/feature_store/biome/ready_r04_v3.csv"
MANIFEST_REL = "data/reference/validation/ready_r04_v3.manifest.json"

TARGET_COLUMNS = [
    "agb_mg_ha",
    "agb_total_mg_ha",
    "agb_total_mg_ha_low",
    "agb_total_mg_ha_high",
    "agb_woody_mg_ha",
    "agb_nonwoody_mg_ha",
]
PROVENANCE_COLUMNS = [
    "observation_id", "site", "source", "source_version", "license",
    "citation", "biome", "fitofisionomia", "fitofisionomia_group",
    "year", "lat", "lon", "crs", "support_area_ha", "mapbiomas_class",
    "boundary_source", "map_year_reference",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _counts(series: pd.Series) -> dict[str, int]:
    return {
        str(key): int(value)
        for key, value in series.fillna("<null>").astype(str).value_counts().items()
    }


def build_dataset_card(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    csv_path = root_p / READY_V3_REL
    manifest_path = root_p / MANIFEST_REL
    frame = pd.read_csv(csv_path, low_memory=False)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    csv_sha = _sha256(csv_path)
    manifest_sha = _sha256(manifest_path)
    columns = list(frame.columns)
    source_counts = _counts(frame["source"]) if "source" in frame.columns else {}
    license_counts = _counts(frame["license"]) if "license" in frame.columns else {}
    biome_counts = _counts(frame["biome"]) if "biome" in frame.columns else {}
    year_values = (
        pd.to_numeric(frame["year"], errors="coerce").dropna()
        if "year" in frame.columns else pd.Series(dtype="float64")
    )
    temporal = {
        "declared_from": "ready_r04_v3.csv (coluna year); manifesto nao traz "
                         "faixa temporal explicita",
        "manifest_has_explicit_temporal_coverage": False,
        "min_year": int(year_values.min()) if len(year_values) else None,
        "max_year": int(year_values.max()) if len(year_values) else None,
        "by_year": {str(int(k)): int(v) for k, v in year_values.astype(int).value_counts().sort_index().items()},
    }
    spatial: dict[str, Any] = {
        "declared_from": "ready_r04_v3.csv (colunas lat/lon); nao representa "
                         "cobertura oficial de bioma nem mascara MapBiomas",
        "manifest_has_explicit_spatial_coverage": False,
    }
    if "lat" in frame.columns and "lon" in frame.columns:
        lat = pd.to_numeric(frame["lat"], errors="coerce").dropna()
        lon = pd.to_numeric(frame["lon"], errors="coerce").dropna()
        spatial.update({
            "lat_min": float(lat.min()) if len(lat) else None,
            "lat_max": float(lat.max()) if len(lat) else None,
            "lon_min": float(lon.min()) if len(lon) else None,
            "lon_max": float(lon.max()) if len(lon) else None,
            "n_rows_with_coordinates": int(
                (pd.to_numeric(frame["lat"], errors="coerce").notna()
                 & pd.to_numeric(frame["lon"], errors="coerce").notna()).sum()
            ),
        })
    historical = (
        (manifest.get("training_use") or {}).get("historical_csvs_frozen") or []
    )
    card = {
        "schema_version": DATASET_CARD_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T62 (Passo 41)",
        "card_type": "dataset_card_experimental_not_mrv_product",
        "experimental": True,
        "champion": False,
        "product_mrv": False,
        "mrv_ready": False,
        "g2_closed": False,
        "scope": {
            "name": "ready_r04_v3",
            "n_rows": int(len(frame)),
            "n_columns": int(len(columns)),
            "target": "agb_total_mg_ha",
            "source_counts": source_counts,
            "biome_counts": biome_counts,
            "description": "dataset canonico experimental de treino interno "
                           "(599 = 590 IFN_SFB + 9 MARACA_PPBIO); nao e "
                           "produto de mapa nem aceite G2/MRV",
        },
        "files": {
            "ready_r04_v3_csv": {
                "path": READY_V3_REL,
                "bytes": int(csv_path.stat().st_size),
                "rows": int(len(frame)),
                "columns": int(len(columns)),
                "sha256": csv_sha,
            },
            "manifest": {
                "path": MANIFEST_REL,
                "bytes": int(manifest_path.stat().st_size),
                "sha256": manifest_sha,
            },
        },
        "origin_by_source": {
            "source_counts": source_counts,
            "historical_csvs_frozen_count": int(len(historical)),
            "historical_csvs_policy": (
                (manifest.get("training_use") or {}).get("historical_csvs")
                or "30 CSVs historicos congelados (D-T6/D-T13); nao sobrescrever"
            ),
            "manifest_source_ready_csv": manifest.get("source"),
            "manifest_policy": manifest.get("policy"),
            "population_decision_d_t13": manifest.get("population_decision_d_t13"),
            "root_cause": manifest.get("root_cause"),
            "manifest_export_version": manifest.get("export_version"),
            "manifest_schema_version": manifest.get("schema_version"),
            "manifest_generated_at": manifest.get("generated_at"),
        },
        "column_domain": {
            "n_columns": int(len(columns)),
            "columns": columns,
            "target_columns": [c for c in TARGET_COLUMNS if c in columns],
            "provenance_columns_present": [
                c for c in PROVENANCE_COLUMNS if c in columns
            ],
            "groups": {
                "target": [c for c in columns if c.startswith("agb_")],
                "climate": [c for c in columns if c.startswith(("clim_", "era5_"))],
                "sentinel2": [c for c in columns if c.startswith("s2_")],
                "mapbiomas": [c for c in columns if c.startswith("mb_")],
                "static": [c for c in columns if c in {"elev", "slope", "aspect"}],
            },
        },
        "coverage": {
            "temporal": temporal,
            "spatial": spatial,
            "manifest_declared_fields": {
                "output": manifest.get("output"),
                "plausibility": manifest.get("plausibility"),
                "consistency": manifest.get("consistency"),
                "features_csv": manifest.get("features_csv"),
                "class_provenance": manifest.get("class_provenance"),
            },
        },
        "license_attribution": {
            "license_counts": license_counts,
            "note": "licencas observadas nas colunas license/citation do CSV; "
                    "CC BY (IFN_SFB) e CC BY 4.0 (MARACA_PPBIO)",
        },
        "uses": {
            "allowed": [
                "treino interno sob gates/CI e sem vazamento espacial/temporal",
                "diagnosticos read-only e comparacao com baseline sob protocolo",
            ],
            "prohibited": [
                "aceite G2/G3/G4 ou declaracao de acuracia de mapa",
                "produto MRV/REDD+ ou divulgacao como mapa operacional",
                "publicacao externa como produto validado",
                "retreino/promocao sem d_t7_acceptance_v1 (M4) e sem G2 final",
            ],
        },
        "known_limitations": [
            "D-T17 ativo: IC conformal sem cobertura validada em biomassa alta",
            "G2 blocked: 0 elegivel pos-2017 com coordenadas; temporal_not_evaluated",
            "I08 excluido das fontes; sem sitios independentes pos-2017",
            "tree_source_v1 com dados sem altura/WD em parte das fontes; "
            "alometria executavel estreita (R-16)",
            "ready.csv legado lenhoso intocado (7.475 linhas; G6 excecoes legadas)",
            "cobertura temporal/espacial declarada do CSV; nao e cobertura "
            "oficial de bioma",
            "13 classes de vegetacao sem observacao no treino; 599 linhas "
            "concentradas em IFN/Maraca (R-11)",
        ],
        "note": "Dataset card experimental D-T62; nao e produto MRV; 0 champion; "
                "nenhum dado alterado; G2 permanece blocked.",
    }
    return card


def verify_dataset_card(
    card: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if card.get("schema_version") != DATASET_CARD_SCHEMA_VERSION:
        issues.append(
            f"schema_version inesperado: {card.get('schema_version')!r}"
        )
    if card.get("experimental") is not True:
        issues.append("card deve declarar experimental=true")
    if card.get("champion") is not False or card.get("mrv_ready") is not False:
        issues.append("card nao pode declarar champion/mrv_ready")
    if card.get("g2_closed") is not False:
        issues.append("card nao pode declarar g2_closed=true")
    files = card.get("files") or {}
    for key, info in files.items():
        rel = str(info.get("path") or "")
        path = root_p / rel
        if not path.exists():
            issues.append(f"arquivo do card ausente: {rel}")
            continue
        actual = _sha256(path)
        if actual != info.get("sha256"):
            issues.append(
                f"hash divergente em {key} ({rel}): card={str(info.get('sha256'))[:8]}… "
                f"atual={actual[:8]}…"
            )
        if "rows" in info:
            rows = int(sum(1 for _ in path.open("r", encoding="utf-8"))) - 1
            if rows != int(info["rows"]):
                issues.append(
                    f"linhas divergentes em {rel}: card={info['rows']} csv={rows}"
                )
    csv_path = root_p / READY_V3_REL
    manifest_path = root_p / MANIFEST_REL
    if csv_path.exists() and manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"manifesto ilegivel: {exc}")
            manifest = {}
        csv_sha = _sha256(csv_path)
        manifest_out = manifest.get("output") or {}
        if manifest_out.get("sha256") and manifest_out["sha256"] != csv_sha:
            issues.append(
                "manifesto output.sha256 diverge do CSV: "
                f"{str(manifest_out['sha256'])[:8]}… vs {csv_sha[:8]}…"
            )
        csv_info = files.get("ready_r04_v3_csv") or {}
        if csv_info.get("sha256") != csv_sha:
            issues.append("card nao cita o sha256 atual do CSV")
        manifest_info = files.get("manifest") or {}
        if manifest_info.get("sha256") != _sha256(manifest_path):
            issues.append("card nao cita o sha256 atual do manifesto")
        if "rows" in (manifest.get("output") or {}):
            if int(manifest_out["rows"]) != int(card.get("scope", {}).get("n_rows", -1)):
                issues.append("scope.n_rows diverge do manifesto")
    return issues


__all__ = [
    "DATASET_CARD_SCHEMA_VERSION",
    "MANIFEST_REL",
    "READY_V3_REL",
    "build_dataset_card",
    "verify_dataset_card",
]
