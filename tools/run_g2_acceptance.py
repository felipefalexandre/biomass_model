"""Passo 19 — execução read-only do G2 acceptance runner no conjunto atual.

Monta observações candidatas (linha congelada pré-2017 + I22 + I20) e o
ceos-check correspondente (frozen: map_year=None; I22: map_year=2018; AFEX:
map_year=2019), usa o relatório LOSO de g2_loso_v1.json e roda
``evaluate_g2_acceptance(..., real_data_confirmed=False)``. Saída esperada:
``status=blocked`` (0/30 por bioma, temporal não avaliado na linha congelada).
Não altera dados/registry; não fecha G2.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.validation.ceos import screen_reference_plots
from biomass_model.validation.g2_acceptance import evaluate_g2_acceptance

REF = Path("data/reference/validation")
OUT = REF / "g2_acceptance_current_v1.json"
FROZEN = REF / "frozen_pre2017_features.csv"
VALIDATION_BASE = Path("data/processed/validation_base/validation_base_all.csv")
PROXIMITY = Path("data/processed/frozen_pre2017/frozen_pre2017_proximity.csv")
LOSO_FILE = REF / "g2_loso_v1.json"


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _criteria_frame(plot_ids: list[str], sources: list[str], *,
                    ceos_level: str, temporal_checked: bool,
                    map_year, fail: set[str] | None = None,
                    criterion_temporal: bool | None = None) -> pd.DataFrame:
    fail = fail or set()
    rows = []
    for plot_id, source in zip(plot_ids, sources):
        row = {
            "plot_id": plot_id,
            "source": source,
            "ceos_level": ceos_level,
            "temporal_checked": bool(temporal_checked),
            "map_year": map_year,
        }
        for col in (
            "criterion_metadata", "criterion_allometry",
            "criterion_definition", "criterion_area", "criterion_coords",
            "criterion_temporal",
        ):
            value = col not in fail
            if col == "criterion_temporal" and criterion_temporal is not None:
                value = bool(criterion_temporal)
            row[col] = value
        rows.append(row)
    return pd.DataFrame(rows)


def _load_frozen() -> tuple[pd.DataFrame, pd.DataFrame]:
    features = pd.read_csv(FROZEN)
    proximity = pd.read_csv(PROXIMITY)[[
        "observation_id", "nearest_train_km", "near_training_primary",
        "validation_primary_kept",
    ]]
    frame = features.merge(proximity, on="observation_id", how="left")
    validation_base = (
        pd.read_csv(VALIDATION_BASE) if VALIDATION_BASE.exists() else None
    )
    if validation_base is not None and len(validation_base):
        meta = validation_base.set_index("observation_id")
        for col in ("biomass_definition", "allometric_equation"):
            if col not in frame.columns:
                frame[col] = ""
            missing = frame[col].fillna("").astype(str).str.strip().isin(
                ["", "nan", "None", "<NA>"]
            )
            fill = frame["observation_id"].astype(str).isin(
                meta.index.astype(str)
            ) & missing
            frame.loc[fill, col] = frame.loc[fill, "observation_id"].astype(str).map(
                meta[col]
            )
    screen = frame.copy()
    screen["plot_id"] = screen["observation_id"].astype(str)
    screen["support_area_ha"] = pd.to_numeric(
        screen.get("parcel_area_ha"), errors="coerce"
    )
    screen["independent"] = True
    screened = screen_reference_plots(screen, map_year=None, require_independent=True)
    ceos = _criteria_frame(
        screened["plot_id"].astype(str).tolist(),
        screened["source"].astype(str).tolist(),
        ceos_level="conditional",
        temporal_checked=False,
        map_year=None,
    )
    # usar levels reais do screening (full/conditional/fail) e critérios reais
    criteria = [
        "criterion_metadata", "criterion_allometry", "criterion_definition",
        "criterion_area", "criterion_coords", "criterion_temporal",
    ]
    for col in criteria:
        ceos[col] = screened[col].fillna(False).astype(bool).to_numpy()
    ceos["ceos_level"] = screened["ceos_level"].astype(str).to_numpy()
    ceos["temporal_checked"] = False
    ceos["map_year"] = np.nan
    obs = pd.DataFrame({
        "plot_id": screened["plot_id"].astype(str),
        "source": screened["source"].astype(str),
        "biome": screened["biome"].fillna("unknown").astype(str),
        "year": pd.to_numeric(screened["year"], errors="coerce"),
        "independent": True,
        "used_in_fit": False,
        "support_area_ha": pd.to_numeric(
            screened.get("parcel_area_ha"), errors="coerce"
        ),
        "location_accuracy_m": pd.to_numeric(
            screened.get("location_accuracy_m"), errors="coerce"
        ),
        "coord_decimals": np.nan,
        "has_height": False,
        "has_wood_density": False,
        "tree_reproducible": False,
        "is_holdout_i08": screened["source"].astype(str).str.upper() == "MARACA_PPBIO",
    })
    return obs, ceos


def _load_i22() -> tuple[pd.DataFrame, pd.DataFrame]:
    obs_csv = REF / "beltran_aleman_2021_observations_v1.csv"
    ingest = json.loads(
        (REF / "beltran_aleman_2021_ingest_v1.json").read_text(encoding="utf-8")
    )
    raw = pd.read_csv(obs_csv)
    year = pd.to_datetime(raw["reference_date"], errors="coerce").dt.year
    obs = pd.DataFrame({
        "plot_id": raw["observation_id"].astype(str),
        "source": raw["source"].astype(str),
        "biome": raw["biome"].fillna("Amazônia").astype(str),
        "year": year,
        "independent": True,
        "used_in_fit": False,
        "support_area_ha": pd.to_numeric(raw["support_area_ha"], errors="coerce"),
        "location_accuracy_m": np.nan,
        "coord_decimals": np.nan,
        "has_height": False,
        "has_wood_density": True,
        "tree_reproducible": True,
        "is_holdout_i08": False,
    })
    fail_map: dict[str, set[str]] = {}
    for row in ingest["ceos_check"]["rows"]:
        fail_map[str(row["plot_id"])] = set(row.get("failed_criteria") or [])
    ceos_rows = []
    for plot_id in obs["plot_id"]:
        failed = fail_map.get(plot_id, set())
        ceos_rows.append(_criteria_frame(
            [plot_id], [obs.loc[obs["plot_id"] == plot_id, "source"].iloc[0]],
            ceos_level="conditional", temporal_checked=True, map_year=2018,
            fail=failed, criterion_temporal=False if "criterion_temporal" in failed else True,
        ))
    ceos = pd.concat(ceos_rows, ignore_index=True)
    return obs, ceos


def _load_afex() -> tuple[pd.DataFrame, pd.DataFrame]:
    obs_csv = REF / "afex_2021_observations_v1.csv"
    ingest = json.loads(
        (REF / "afex_2021_ingest_v1.json").read_text(encoding="utf-8")
    )
    raw = pd.read_csv(obs_csv)
    year = pd.to_datetime(raw["reference_date"], errors="coerce").dt.year
    obs = pd.DataFrame({
        "plot_id": raw["observation_id"].astype(str),
        "source": raw["source"].astype(str),
        "biome": raw["biome"].fillna("Amazônia").astype(str),
        "year": year,
        "independent": True,
        "used_in_fit": False,
        "support_area_ha": pd.to_numeric(raw["support_area_ha"], errors="coerce"),
        "location_accuracy_m": np.nan,
        "coord_decimals": np.nan,
        "has_height": False,
        "has_wood_density": True,
        "tree_reproducible": True,
        "is_holdout_i08": False,
    })
    # critérios por parcela: 32 condicionais, coords falha em todas; resto passa
    ceos = _criteria_frame(
        obs["plot_id"].astype(str).tolist(),
        obs["source"].astype(str).tolist(),
        ceos_level="conditional", temporal_checked=True, map_year=2019,
        fail={"criterion_coords"}, criterion_temporal=True,
    )
    # confere coerência com contagem do ingest
    passes = ingest["ceos_check"]["criteria_pass_counts"]
    if int(passes.get("criterion_coords", 0)) != 0:
        raise SystemExit("esperado criterion_coords=0 falhas no AFEX ingest")
    return obs, ceos


def main() -> int:
    obs_frozen, ceos_frozen = _load_frozen()
    obs_i22, ceos_i22 = _load_i22()
    obs_afex, ceos_afex = _load_afex()
    observations = pd.concat([obs_frozen, obs_i22, obs_afex], ignore_index=True)
    ceos = pd.concat([ceos_frozen, ceos_i22, ceos_afex], ignore_index=True)
    loso = json.loads(LOSO_FILE.read_text(encoding="utf-8"))
    loso_report = loso["loso"]["primary_kept"]["rf_baseline"]["report"]
    result = evaluate_g2_acceptance(
        observations, ceos, loso_report,
        required_strata=("Amazônia", "Cerrado"),
        stratum_col="biome", min_per_stratum=30, min_year=2018,
        real_data_confirmed=False,
    )
    result["inputs"] = {
        FROZEN.as_posix(): {"sha256": _sha256(FROZEN)},
        (REF / "beltran_aleman_2021_observations_v1.csv").as_posix(): {
            "sha256": _sha256(REF / "beltran_aleman_2021_observations_v1.csv")
        },
        (REF / "afex_2021_observations_v1.csv").as_posix(): {
            "sha256": _sha256(REF / "afex_2021_observations_v1.csv")
        },
        LOSO_FILE.as_posix(): {"sha256": _sha256(LOSO_FILE)},
    }
    result["current_set_summary"] = {
        "by_source_counts": {
            str(k): int(v) for k, v in
            observations["source"].value_counts().items()
        },
        "frozen_temporal_checked": False,
        "frozen_map_year": None,
        "i22_map_year": 2018,
        "afex_map_year": 2019,
        "note": "execucao dry-run do conjunto atual (real_data_confirmed=false); "
                "0/30 elegiveis pos-2017 em Amazonia e Cerrado; temporal nao "
                "avaliado na linha congelada (map_year=None)",
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "status": result["status"],
        "g2_closed": result["g2_closed"],
        "n_eligible": result["n_eligible"],
        "by_stratum": result["by_stratum"],
        "failures": result["failures"],
        "failures_by_source": result["failures_by_source"],
        "checks": result["checks"],
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
