"""Testes da ponte target -> observacoes canonicas e da amostragem."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from biomass_model.target_observations import (
    sample_target,
    target_to_observations,
    write_observations,
)


def _target(n: int = 12) -> pd.DataFrame:
    rows = []
    for i in range(n):
        tier = "A" if i < 2 else "B"
        biome = "Amazônia" if i % 2 == 0 else "Cerrado"
        fito = "Floresta Ombrófila Densa" if biome == "Amazônia" else "Savana"
        classe = 3 if biome == "Amazônia" else 4
        rows.append({
            "ua": f"UA_{i:02d}", "tier": tier,
            "suporte": "pixel_30m" if tier == "A" else "celula_1km",
            "source": "IFN/SFB", "source_version": "teste",
            "ano": 2018, "bioma": biome, "uf": "AM", "municipio": "X",
            "fitofisionomia": fito, "tipologia": fito,
            "classe_mapbiomas": classe,
            "classe_mapbiomas_nome": "Formacao",
            "agb_min_mg_ha": 10.0, "agb_mg_ha": 20.0,
            "agb_mediana_mg_ha": 20.0, "agb_max_mg_ha": 30.0,
            "n_equacoes": 5, "spread_razao": 2.0,
            "precisao_decimais": 3 if tier == "A" else 2,
            "area_pegada_ha": 0.4, "area_celula_ha": 0.09,
            "n_repeticoes": 1, "fracao_coberta_media": 0.5,
            "mb_share_compativel": 1.0, "ibge_share_compativel": 1.0,
            "plausivel": True, "target_estimator": "mediana_entre_equacoes",
            "lon": -60.0 + i * 0.01, "lat": -10.0,
        })
    return pd.DataFrame(rows)


def test_target_to_observations_maps_schema_and_status():
    obs = target_to_observations(_target(4))
    assert len(obs) == 4
    assert {"observation_id", "geometry_wkt", "agb_mg_ha", "license",
            "model_status", "fitofisionomia_group"}.issubset(obs.columns)
    first = obs[obs["observation_id"] == "target:UA_00"].iloc[0]
    third = obs[obs["observation_id"] == "target:UA_03"].iloc[0]
    assert first["observation_id"] == "target:UA_00"
    assert first["model_status"] == "validation"  # Tier A
    assert third["model_status"] == "training"    # Tier B
    assert first["location_accuracy_m"] == 55.66
    assert third["location_accuracy_m"] == 556.6
    assert first["agb_uncertainty_mg_ha"] == 10.0
    assert first["reference_date"] == "2018-01-01"
    assert "reference_date_year_only" in first["quality_flags"]
    assert first["fitofisionomia_group"] == "forest"
    assert third["fitofisionomia_group"] == "savanna"
    assert first["evidence_tier"] == "T1"
    assert first["support_type"] == "plot"
    assert first["spatial_use"] == "buffer"
    assert "upscaled_to_1km" in third["quality_flags"]
    assert "spatial_use_30m_aggregate" in third["quality_flags"]
    assert first["allometric_equation"] == "median_of_5_equations"
    assert "allometric_equation_from_n_equacoes" in first["quality_flags"]
    assert first["biomass_definition"] == "not_recorded"
    assert "biomass_definition_incomplete" in first["quality_flags"]
    assert first["independent"] == "false"
    assert first["tree_reproducible"] == "false"
    assert "equation_half_range=" in first["uncertainty_components"]
    # AGB total no caminho canonico: lenhosa 20 + nao lenhosa 2 (classe 3, floresta)
    assert first["agb_woody_mg_ha"] == 20.0
    assert first["agb_nonwoody_mg_ha"] == 2.0
    assert first["agb_total_mg_ha"] == 22.0
    assert first["agb_mg_ha"] == 22.0
    assert first["agb_total_method"] == "woody_ifn_plus_nonwoody_default_v1"
    assert first["agb_total_quality"] == "estimated_nonwoody"
    assert first["method"] == "woody_ifn_plus_nonwoody_default_v1"
    assert first["plausibility_flag"] == "false"
    assert first["agb_target_definition"] == "total_v1"
    assert first["agb_fallback_reason"] == ""


def test_target_to_observations_flags_implausible_with_reason():
    target = _target(4)
    target.loc[0, "agb_mg_ha"] = 0.05
    target.loc[0, "classe_mapbiomas"] = 33  # sem harmonizacao -> fallback lenhoso
    target.loc[1, "agb_mg_ha"] = 1944.75
    obs = target_to_observations(target, woody_fallback="allow").set_index(
        "observation_id"
    )
    low = obs.loc["target:UA_00"]
    high = obs.loc["target:UA_01"]
    assert low["plausibility_flag"] == "true"
    assert "abaixo_minimo_suspeito" in low["plausibility_reason"]
    assert "agb_total_unavailable_using_woody" in low["quality_flags"]
    assert low["agb_target_definition"] == "woody_fallback"
    assert low["agb_fallback_reason"] == "unknown_class"
    assert high["plausibility_flag"] == "true"
    assert "acima_limite_plausivel" in high["plausibility_reason"]
    assert high["agb_target_definition"] == "total_v1"


def test_target_to_observations_prevents_silent_mixed_target(tmp_path):
    target = _target(4)
    target.loc[0, "classe_mapbiomas"] = 33  # fallback; demais sao total_v1

    excluded = target_to_observations(target)
    assert len(excluded) == 3
    assert set(excluded["agb_target_definition"]) == {"total_v1"}
    excluded_list = excluded.attrs["excluded_woody_fallback"]
    assert len(excluded_list) == 1
    assert excluded_list[0]["observation_id"] == "target:UA_00"
    assert excluded_list[0]["reason"] == "unknown_class"
    assert excluded.attrs["target_version"] == "agb_target_v1"

    mixed = target_to_observations(target, woody_fallback="allow")
    assert len(mixed) == 4
    counts = mixed["agb_target_definition"].value_counts().to_dict()
    assert counts == {"total_v1": 3, "woody_fallback": 1}
    fallback_row = mixed[mixed["agb_target_definition"] == "woody_fallback"].iloc[0]
    assert fallback_row["agb_fallback_reason"] == "unknown_class"

    # write_observations recusa mistura por default; opt-in grava metadados
    with pytest.raises(ValueError, match="woody_fallback"):
        write_observations(mixed, tmp_path / "mixed.csv")
    report = write_observations(
        mixed, tmp_path / "mixed_allowed.csv",
        report_path=tmp_path / "mixed_allowed.json",
        allow_woody_fallback=True,
    )
    assert report["target"]["version"] == "agb_target_v1"
    assert report["target"]["definitions"] == {"total_v1": 3, "woody_fallback": 1}
    assert report["target"]["n_woody_fallback"] == 1
    assert report["target"]["woody_fallback_allowed"] is True

    # mapbiomas_class ausente: motivo explicito por linha e default exclui tudo
    no_class = target.drop(columns=["classe_mapbiomas"])
    with pytest.raises(ValueError, match="woody_fallback"):
        target_to_observations(no_class)
    allowed = target_to_observations(no_class, woody_fallback="allow")
    assert set(allowed["agb_target_definition"]) == {"woody_fallback"}
    assert set(allowed["agb_fallback_reason"]) == {"mapbiomas_class_missing"}


def test_sample_is_stratified_and_reproducible():
    target = _target(12)
    first = sample_target(target, 8, tier="B", seed=7)
    second = sample_target(target, 8, tier="B", seed=7)

    assert len(first) == 8
    assert set(first["tier"]) == {"B"}
    assert list(first["ua"]) == list(second["ua"])
    assert first.groupby(["bioma", "fitofisionomia_group"]).size().min() >= 1

    all_rows = sample_target(target, 100, seed=1)
    assert len(all_rows) == len(target)


def test_write_observations_manifest(tmp_path):
    obs = target_to_observations(_target(4))
    out = tmp_path / "obs.csv"
    manifest = tmp_path / "obs.json"
    report = write_observations(obs, out, report_path=manifest,
                                params={"sample": 4})
    assert out.exists() and manifest.exists()
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["rows"] == 4
    assert payload["by_tier"] == {"B": 2, "A": 2}
    assert report["sha256"] == payload["sha256"]
    assert report["artifacts"]["csv"]["sha256"] == payload["sha256"]
    assert report["artifacts"]["manifest"]["path"] == str(manifest)
    assert len(report["artifacts"]["manifest"]["sha256"]) == 64
    assert report["plausibility"]["n_flagged"] == 0
    assert report["target"]["version"] == "agb_target_v1"
    assert report["target"]["definitions"] == {"total_v1": 4}
    assert report["target"]["n_woody_fallback"] == 0
