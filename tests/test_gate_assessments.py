import copy

import pytest

from biomass_model.assess_gates import (
    assess_g0,
    assess_g1,
    assess_g3,
    assess_g4,
    assess_g5,
    assess_g7,
    build_gate_assessment,
)


def _sha(ch="a"):
    return ch * 64


def test_gate_assessment_generic_validation_and_fail_closed():
    with pytest.raises(ValueError, match="status invalido"):
        build_gate_assessment("G0", "ok")
    with pytest.raises(ValueError, match="gate invalido"):
        build_gate_assessment("G2", "parcial")
    with pytest.raises(ValueError, match="blocker sem dono"):
        build_gate_assessment(
            "G4", "parcial", blockers=[{"blocker": "x"}],
        )
    with pytest.raises(ValueError, match="exception sem owner/ticket"):
        build_gate_assessment(
            "G5", "fechado_com_excecoes", exceptions=[{"ticket": "T"}],
        )
    with pytest.raises(ValueError, match="evidence sha256 invalido"):
        build_gate_assessment(
            "G1", "parcial",
            evidence=[{"ref": "x.json", "sha256": "not-a-sha"}],
        )
    out = build_gate_assessment(
        "G4", "fechado",
        blockers=[{"blocker": "x", "owner": "QA"}],
        evidence=[{"ref": "doc", "sha256": _sha()}],
        checks={"ok": True},
    )
    assert out["status"] == "parcial"
    assert out["requested_status"] == "fechado"
    assert out["reverted_to_parcial_due_to_blockers"] is True
    assert out["checks"]["ok"] is True
    assert out["checks"]["no_blockers"] is False


def _cards():
    return [
        {"path": f"card{i}.json", "sha256": _sha("b"), "experimental": True,
         "champion": False, "mrv_ready": False, "changelog_entries": 2,
         "limitations_count": 3}
        for i in range(3)
    ]


def test_assessors_aggregate_each_gate_with_honest_status():
    ev = [{"ref": "artifact.json", "sha256": _sha()}]

    g0 = assess_g0(_cards(), evidence=ev)
    assert g0["gate"] == "G0" and g0["status"] == "parcial"
    assert g0["checks"]["all_experimental"] is True
    assert g0["checks"]["none_champion"] is True
    assert g0["blockers"] and all(b.get("owner") for b in g0["blockers"])

    good_g1 = assess_g1(
        {"rows": 599, "sha256": _sha(), "manifest_exists": True},
        {"n_flagged": 0, "observed_max_mg_ha": 458.2,
         "observed_min_mg_ha": 0.1, "max_allowed_mg_ha": 500.0,
         "min_allowed_mg_ha": 0.1},
        {"licenses_present": True, "class_provenance": True,
         "tree_source_schema": "tree_source_v1", "record_hash_stable": True},
        "fechado_com_excecoes_conhecidas",
        [{"ticket": "G6-TABLE-READY-FAIXA", "owner": "ciencia/dados",
          "flag": "acima_faixa", "n": 10, "table": "ready.csv"}],
        evidence=ev,
    )
    assert good_g1["status"] == "fechado_com_excecoes"
    assert good_g1["blockers"] == []
    assert good_g1["exceptions"][0]["ticket"] == "G6-TABLE-READY-FAIXA"
    bad_g1 = assess_g1(
        {"rows": 599, "sha256": _sha(), "manifest_exists": True},
        {"n_flagged": 1, "observed_max_mg_ha": 900.0,
         "observed_min_mg_ha": 0.1, "max_allowed_mg_ha": 500.0,
         "min_allowed_mg_ha": 0.1},
        {"licenses_present": True, "class_provenance": True,
         "tree_source_schema": "tree_source_v1", "record_hash_stable": True},
        "fechado_com_excecoes_conhecidas",
        [{"ticket": "T", "owner": "ciencia/dados"}], evidence=ev,
    )
    assert bad_g1["status"] == "parcial"
    assert bad_g1["checks"]["plausibility_bounds"] is False
    assert any("plausibilidade" in b["blocker"] or "fora de" in b["blocker"]
               for b in bad_g1["blockers"])

    g3_good = assess_g3(
        {"present": True, "n": 599, "cv_plus_coverage": 0.90},
        d_t17_active=False,
        dossier={"status": "ready_for_signoff", "ready_for_signoff": True,
                 "checks": {"acceptance_metrics_complete": True}},
        evidence=ev,
    )
    assert g3_good["status"] == "fechado"
    g3_real = assess_g3(
        {"present": True, "n": 599, "cv_plus_coverage": 0.90},
        d_t17_active=True,
        dossier={"status": "blocked_without_real_data",
                 "ready_for_signoff": False,
                 "checks": {"acceptance_metrics_complete": False}},
        evidence=ev,
    )
    assert g3_real["status"] == "parcial"
    assert any("D-T17" in b["blocker"] for b in g3_real["blockers"])
    assert all(b.get("owner") for b in g3_real["blockers"])

    g4_good = assess_g4(
        {"canonical_classes_count": 24, "contract_version": "reissue_v2",
         "fail_closed": True},
        {"policy": "support_min_n_v1", "min_n": 3,
         "unsupported_declared": True, "classes_without_support": 0},
        {"templates_covered": 2, "fitofisionomia_source": "ibge_raster"},
        {"calibrated_error_rates": True, "signal_only": False},
        evidence=ev,
    )
    assert g4_good["status"] == "fechado"
    g4_real = assess_g4(
        {"canonical_classes_count": 24, "contract_version": "reissue_v2",
         "fail_closed": True},
        {"policy": "support_min_n_v1", "min_n": 3,
         "unsupported_declared": True, "classes_without_support": 13},
        {"templates_covered": 2, "fitofisionomia_source": "ibge_raster"},
        {"calibrated_error_rates": False, "signal_only": True},
        evidence=ev,
    )
    assert g4_real["status"] == "parcial"
    assert g4_real["checks"]["aoa_calibrated"] is False
    assert g4_real["checks"]["all_classes_supported"] is False
    assert all(b.get("owner") for b in g4_real["blockers"])

    drill_good = {
        "schema_version": "reproducibility_drill_v2",
        "record_hash_stability": {"stable": True},
        "all_fixed_timestamp_deterministic_match": True,
        "all_contracts_match": True,
        "reissue_v2_report_matches_except_joblib_hashes": True,
        "joblib_blob_exception": {
            "ticket": "G5-JOBLIB-BLOB-NAO-DETERMINISTICO",
            "owner": "engenharia/QA", "status": "not_byte_reproducible",
            "policy": "D-T50", "reason": "x", "n_bundles": 11,
            "n_byte_identical": 0,
        },
    }
    g5_good = assess_g5(
        lock={"sha256": _sha(), "schema_version": "environment_lock_v1"},
        lock_check={"status": "ok", "n_divergences": 0},
        drill=drill_good,
        tests={"passed": 380, "failed": 0, "errors": 0, "skipped": 0,
               "min_required": 379, "junit_sha256": _sha()},
        evidence=ev,
    )
    assert g5_good["status"] == "fechado_com_excecoes"
    assert g5_good["blockers"] == []
    assert g5_good["exceptions"][0]["ticket"] == (
        "G5-JOBLIB-BLOB-NAO-DETERMINISTICO"
    )
    g5_drift = assess_g5(
        lock={"sha256": _sha(), "schema_version": "environment_lock_v1"},
        lock_check={"status": "drift", "n_divergences": 2},
        drill=drill_good,
        tests={"passed": 380, "failed": 0, "errors": 0, "skipped": 0,
               "min_required": 379, "junit_sha256": _sha()},
        evidence=ev,
    )
    assert g5_drift["status"] == "parcial"
    assert g5_drift["checks"]["lock_ok"] is False
    assert any("drift" in b["blocker"] for b in g5_drift["blockers"])

    audit = {
        "status": "ok", "g7_status": "parcial",
        "checks": {"hashes_match": True, "no_unindexed_json": True},
    }
    index = {"sha256": _sha(), "schema_version": "g7_traceability_index_v2"}
    g7_real = assess_g7(index, audit, _cards(), g2_closed=False,
                        external_audit_done=False, evidence=ev)
    assert g7_real["status"] == "parcial"
    assert any("G2" in b["blocker"] for b in g7_real["blockers"])
    assert all(b.get("owner") for b in g7_real["blockers"])
    g7_closed = assess_g7(index, audit, _cards(), g2_closed=True,
                          external_audit_done=True, evidence=ev)
    assert g7_closed["status"] == "fechado"
