import hashlib

import numpy as np
import pandas as pd
import pytest

from biomass_model.validation.g2_draft import (
    G2_DRAFT_SCHEMA_VERSION,
    artifact_hashes,
    build_g2_draft,
    oof_metrics,
    stratified_metrics,
)


def _oof_frame():
    return pd.DataFrame({
        "observed": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0],
        "predicted": [12.0, 18.0, 33.0, 37.0, 55.0, 57.0],
        "source": ["A", "A", "B", "B", "C", "C"],
        "biome": ["x", "x", "y", "y", "y", "y"],
        "mapbiomas_class": [3, 3, 4, 4, 3, 3],
    })


def test_artifact_hashes_are_deterministic_and_fail_closed(tmp_path):
    a = tmp_path / "a.txt"
    a.write_bytes(b"conteudo-a")
    b = tmp_path / "b.bin"
    b.write_bytes(b"")
    first = artifact_hashes({"S1": [a, b]})
    second = artifact_hashes({"S1": [a, b]})
    assert first == second
    assert first["S1"][0]["sha256"] == hashlib.sha256(b"conteudo-a").hexdigest()
    assert first["S1"][0]["bytes"] == len(b"conteudo-a")
    assert first["S1"][1]["sha256"] == hashlib.sha256(b"").hexdigest()
    with pytest.raises(FileNotFoundError):
        artifact_hashes({"S1": [tmp_path / "ausente.txt"]})


def test_oof_metrics_and_stratified_min_n():
    frame = _oof_frame()
    overall = oof_metrics(frame["observed"], frame["predicted"])
    assert overall["n"] == 6
    assert overall["rmse"] == pytest.approx(np.sqrt(np.mean((frame["predicted"] - frame["observed"]) ** 2)))
    assert overall["bias"] == pytest.approx(float((frame["predicted"] - frame["observed"]).mean()))
    assert overall["r"] > 0.9
    strat = stratified_metrics(
        frame, strata=("source", "biome", "mapbiomas_class"),
        agb_edges=(0.0, 40.0, 100.0), min_n=3,
    )
    assert strat["overall"]["n"] == 6
    assert set(strat["by_stratum"]["source"]) == {"A", "B", "C"}
    assert strat["by_stratum"]["source"]["A"]["n"] == 2
    assert strat["by_stratum"]["source"]["A"]["status"] == "not_reported_n_lt_3"
    assert strat["by_stratum"]["source"]["A"]["r2"] is None
    assert strat["by_stratum"]["biome"]["y"]["n"] == 4
    assert strat["by_stratum"]["biome"]["y"]["status"] == "ok"
    assert strat["by_range"][0]["range"] == "0-40"
    assert strat["by_range"][0]["n"] == 3
    assert strat["by_range"][1]["range"] == "40-100"
    assert strat["by_range"][1]["n"] == 3


def test_build_g2_draft_is_explicitly_draft_never_promotion():
    draft = build_g2_draft(
        source_checklist={"protocol": "ceos_source_checklist_v1", "n_sources": 2},
        artifact_hashes={"S1": [{"path": "a", "bytes": 1, "sha256": "0" * 64}],
                         "S2": [{"path": "b", "bytes": 2, "sha256": "1" * 64}]},
        loso_primary={"n": 6, "n_oof": 6, "oof_coverage": 1.0},
        loso_all={"n": 6, "n_oof": 6, "oof_coverage": 1.0},
        stratification_primary={"overall": {"n": 6}},
        ceos_check={"temporal_checked": False, "by_level": {"conditional": 6}},
        sources_processed=["S1", "S2"],
        blocks=[{"source_id": "I19", "missing": "acesso", "owner": "dados", "deadline": "2027-01-31"}],
        notes=["nao e validacao G2 fechada"],
    )
    assert draft["schema_version"] == G2_DRAFT_SCHEMA_VERSION
    assert draft["status"] == "draft"
    assert draft["g2_closed"] is False
    assert draft["promotion_eligible"] is False
    assert draft["champion"] is False
    assert draft["registry_changed"] is False
    assert draft["sources_processed"] == ["S1", "S2"]
    assert "nao_fecha_g2" in draft["flags"]
    assert draft["blocks"][0]["source_id"] == "I19"
    assert draft["source_checklist"]["protocol"] == "ceos_source_checklist_v1"
    assert draft["artifact_hashes"]["S1"][0]["sha256"] == "0" * 64

def test_ceos_coverage_summary_counts_levels_and_failed_criteria():
    from biomass_model.validation.g2_draft import ceos_coverage_summary

    frame = pd.DataFrame({
        "source": ["A", "A", "B", "B"],
        "biome": ["x", "x", "y", "y"],
        "ceos_level": ["full", "full", "conditional", "conditional"],
        "criterion_metadata": [True, True, True, True],
        "criterion_allometry": [True, True, True, True],
        "criterion_definition": [True, True, True, True],
        "criterion_area": [True, True, False, False],
        "criterion_coords": [True, True, True, True],
        "criterion_temporal": [True, True, True, True],
        "n_fail": [0, 0, 1, 1],
    })
    summary = ceos_coverage_summary(frame)
    assert summary["n"] == 4
    assert summary["by_level"] == {"full": 2, "conditional": 2}
    assert summary["by_source"]["A"]["n"] == 2
    assert summary["by_source"]["A"]["by_level"] == {"full": 2}
    assert summary["by_source"]["A"]["failed_criteria"]["criterion_area"] == 0
    assert summary["by_source"]["B"]["by_level"] == {"conditional": 2}
    assert summary["by_source"]["B"]["failed_criteria"]["criterion_area"] == 2
    assert summary["by_source"]["B"]["failed_criteria"]["criterion_coords"] == 0
    assert summary["failed_criteria"]["criterion_area"] == 2
