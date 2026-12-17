"""Passo 16.0.2 — cobertura real do G2 draft e lacuna ate >=30 por bioma/estrato.

Le somente os artefatos versionados/monitorados da linha congelada pre-2017 e
gera ``data/reference/validation/g2_draft_coverage_v1.json`` com full vs
conditional por fonte e criterio falho (CEOS e projeto), alem da lacuna do
criterio do projeto (D-T25: >=30 parcelas independentes pos-2017 por
bioma/estrato). Nao altera artefatos do Passo 15.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.validation.ceos import screen_reference_plots
from biomass_model.validation.g2_draft import ceos_coverage_summary

OUT = Path("data/reference/validation/g2_draft_coverage_v1.json")
FROZEN = Path("data/reference/validation/frozen_pre2017_features.csv")
VALIDATION_BASE = Path("data/processed/validation_base/validation_base_all.csv")
PROXIMITY = Path("data/processed/frozen_pre2017/frozen_pre2017_proximity.csv")


def main() -> int:
    features = pd.read_csv(FROZEN)
    proximity = pd.read_csv(PROXIMITY)[[
        "observation_id", "nearest_train_km", "near_training_primary",
        "validation_primary_kept",
    ]]
    frame = features.merge(proximity, on="observation_id", how="left")

    validation_base = pd.read_csv(VALIDATION_BASE) if VALIDATION_BASE.exists() else None
    metadata_filled = {"biomass_definition": 0, "allometric_equation": 0}
    if validation_base is not None and len(validation_base):
        meta = validation_base.set_index("observation_id")
        for col in ("biomass_definition", "allometric_equation"):
            missing = frame[col].fillna("").astype(str).str.strip().isin(
                ["", "nan", "None", "<NA>"]
            )
            fill_mask = frame["observation_id"].astype(str).isin(
                meta.index.astype(str)
            ) & missing
            values = frame.loc[fill_mask, "observation_id"].astype(str).map(meta[col])
            frame.loc[fill_mask, col] = values
            metadata_filled[col] = int(values.notna().sum())

    frame["plot_id"] = frame["observation_id"].astype(str)
    frame["support_area_ha"] = pd.to_numeric(frame.get("parcel_area_ha"), errors="coerce")
    frame["independent"] = True
    if "nearest_train_km" in frame.columns:
        frame["distance_to_training_km"] = pd.to_numeric(
            frame["nearest_train_km"], errors="coerce"
        )
    screened = screen_reference_plots(frame, map_year=None, require_independent=True)
    screened["validation_primary_kept"] = frame["validation_primary_kept"].to_numpy()
    primary = screened[screened["validation_primary_kept"].astype(bool)].copy()

    criteria_origin = {
        "criterion_metadata": "CEOS: equacao/definicao/data presentes",
        "criterion_allometry": "CEOS: equacao alometrica informada",
        "criterion_definition": "CEOS: definicao AGB acima do solo",
        "criterion_area": "CEOS: area de suporte >=0.25 ha ou upscaled declarado",
        "criterion_coords": "CEOS: coords >=4 casas ou precisao <=30 m",
        "criterion_temporal": "CEOS: |ano - ano do mapa| <=2 (nao avaliado: map_year=None)",
        "project_criterion_independent": "projeto: parcela independente do treino",
        "project_criterion_buffer": "projeto: distancia >=25 km do treino",
    }
    breakdown = {
        "criteria_origin": criteria_origin,
        "screen_map_year": None,
        "temporal_checked": False,
        "metadata_filled_from_validation_base": metadata_filled,
        "all": ceos_coverage_summary(screened),
        "primary_kept": ceos_coverage_summary(primary),
        "by_source_primary_kept": {
            source: {
                "n": int(len(group)),
                "by_level": group["ceos_level"].value_counts().to_dict(),
                "failed_criteria": {
                    col: int((~group[col].fillna(False).astype(bool)).sum())
                    for col in screened.columns
                    if col.startswith("criterion_")
                    or col.startswith("project_criterion_")
                },
            }
            for source, group in primary.groupby("source")
        },
    }

    # Lacuna para o criterio do projeto (D-T25): >=30 parcelas independentes
    # pos-2017 por bioma/estrato. A linha congelada pre-2017 NAO conta.
    biome_counts = (
        primary.groupby("biome").size().astype(int).to_dict()
        if len(primary) else {}
    )
    by_source_biome = (
        primary.groupby(["biome", "source"]).size().astype(int).to_dict()
        if len(primary) else {}
    )
    proximity_filter = {
        "rule": "validation_primary_kept exclui <=25 km do treino (criterio do projeto)",
        "excluded_all": int((~frame["validation_primary_kept"].astype(bool)).sum()),
        "excluded_by_source": (
            frame.loc[~frame["validation_primary_kept"].astype(bool), "source"]
            .value_counts().astype(int).to_dict()
        ),
        "kept_all": int(frame["validation_primary_kept"].astype(bool).sum()),
    }
    gap = {
        "project_rule": "D-T25: >=30 parcelas independentes pos-2017 por "
                        "bioma/estrato, CEOS sem falha critica, area/coords/H/WD/"
                        "licenca documentados; holdout interno Maraca nao conta",
        "post2017_independent_eligible": {"Amazônia": 0, "Cerrado": 0},
        "eligible_total": 0,
        "conditional_pre2017_primary_kept_reference": {
            biome: int(count) for biome, count in biome_counts.items()
        },
        "conditional_pre2017_by_biome_source": {
            f"{biome}|{source}": int(count)
            for (biome, source), count in by_source_biome.items()
        },
        "gaps": [
            {
                "biome": "Amazônia",
                "eligible_post2017": 0,
                "needed": 30,
                "conditional_reference": int(biome_counts.get("Amazônia", 0)),
                "what_is_missing": "0 parcelas independentes pos-2017; "
                                   "54 condicionais pre-2017 (CEDA 23 + FN 31) "
                                   "nao contam pelo D-T25",
            },
            {
                "biome": "Cerrado",
                "eligible_post2017": 0,
                "needed": 30,
                "conditional_reference": int(biome_counts.get("Cerrado", 0)),
                "what_is_missing": "0 parcelas independentes pos-2017; "
                                   "27 condicionais pre-2017 (PLOS, area/suporte "
                                   "ausente; 23 excluidas <=25 km) — faltam >=3 "
                                   "mesmo na referencia condicional",
            },
        ],
        "g2_draft_decision": "g2 draft permanece draft (g2_closed=false); "
                             "nenhuma fonte nova pos-2017 nesta janela se "
                             "bloqueada por acesso/registro/metadados",
    }

    payload = {
        "schema_version": "g2_draft_coverage_v1",
        "date": "2026-12-17",
        "ticket": "R-06/R-07 (Passo 16.0.2)",
        "source_files": {
            FROZEN.as_posix(): None,
            PROXIMITY.as_posix(): None,
            VALIDATION_BASE.as_posix(): None,
        },
        "breakdown": breakdown,
        "proximity_filter": proximity_filter,
        "g2_gap_project_criterion": gap,
    }
    # hashes das fontes de entrada para rastreabilidade
    import hashlib

    def _sha(path: Path) -> str | None:
        if not path.exists():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    payload["source_files"] = {
        path: {"sha256": _sha(Path(path))} for path in payload["source_files"]
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha(OUT),
        "all_by_level": breakdown["all"]["by_level"],
        "primary_by_level": breakdown["primary_kept"]["by_level"],
        "primary_by_source": breakdown["by_source_primary_kept"],
        "gaps": gap["gaps"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
