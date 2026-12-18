import copy

from biomass_model.assess_g6 import build_g6_assessment


def _fixtures():
    sweep = {
        "schema_version": "qa_raster_sweep_v1",
        "n_rasters": 2, "status": "warn",
        "by_status": {"pass": 1, "warn": 1, "fail": 0},
        "by_flag": {},
    }
    triage = {
        "schema_version": "g6_raster_warn_triage_v1",
        "n_pass_sweep": 1, "n_warn_or_fail": 1,
        "n_expected": 1, "n_anomalies": 0,
        "by_classification": {"expected_domain_or_clip_nodata": 1},
        "by_pattern": {"mascara_estrutural_dominio_ou_recorte": 1},
        "by_check": {"valores_finitos": {"expected": 1, "anomaly": 0}},
        "items": [{
            "path": "r.tif", "classification": "expected_domain_or_clip_nodata",
            "expected": True, "ticket": None, "owner": "QA/geoespacial",
        }],
        "anomalies": [],
        "g6_status": "parcial",
    }
    table_sweep = {
        "schema_version": "qa_table_sweep_v1",
        "n_tables": 1, "status": "warn",
        "by_status": {"pass": 0, "warn": 1, "fail": 0},
        "by_flag": {"acima_faixa": 2, "fora_dominio": 1},
        "by_table": {"data/ready.csv": "warn"},
        "items": [{
            "path": "data/ready.csv", "label": "ready.csv",
            "by_flag": {"acima_faixa": 2, "fora_dominio": 1},
        }],
        "triage": {
            "all_anomalies_owned": True,
            "unexpected_findings": [],
            "findings": [
                {
                    "table": "data/ready.csv", "table_label": "ready.csv",
                    "flag": "acima_faixa", "n": 2,
                    "owner": "ciencia/dados",
                    "ticket": "G6-TABLE-READY-FAIXA",
                    "next_command": "revisar", "known_registered": True,
                },
                {
                    "table": "data/ready.csv", "table_label": "ready.csv",
                    "flag": "fora_dominio", "n": 1,
                    "owner": "ciencia/dados",
                    "ticket": "G6-TABLE-READY-DOMINIO",
                    "next_command": "revisar", "known_registered": True,
                },
            ],
        },
    }
    findings = {
        "schema_version": "g6_ready_table_findings_v1",
        "summary": {
            "n_findings": 3,
            "by_flag": {"acima_faixa": 2, "fora_dominio": 1},
            "by_ticket": {
                "G6-TABLE-READY-FAIXA": 2,
                "G6-TABLE-READY-DOMINIO": 1,
            },
            "by_class": {"NaN": 2, "25": 1},
            "exclusion_reason_counts_v3": {
                "mapbiomas_class_missing": 2, "unknown_class": 1,
            },
            "v3_rows": 599, "v3_max_agb_mg_ha": 456.2,
            "v3_n_above_600": 0, "v3_n_outside_domain": 0,
            "all_findings_excluded_with_reason_v3": True,
            "tables_unchanged": True,
        },
        "files": {"ready_csv": {"sha256": "a" * 64}},
    }
    return sweep, triage, table_sweep, findings


def test_g6_assessment_closes_with_known_legacy_exceptions():
    sweep, triage, table_sweep, findings = _fixtures()
    before = copy.deepcopy((sweep, triage, table_sweep, findings))
    out = build_g6_assessment(
        sweep, triage, table_sweep, findings,
        source_hashes={"sweep.json": {"sha256": "b" * 64}},
        date="2026-12-18",
    )
    assert (sweep, triage, table_sweep, findings) == before
    assert out["schema_version"] == "g6_assessment_v1"
    assert out["status"] == "fechado_com_excecoes_conhecidas"
    assert out["g6_status"] == "fechado_com_excecoes_conhecidas"
    assert out["blockers"] == []
    assert out["n_exceptions"] == 2
    assert out["closed_exception_tickets"] == [
        "G6-TABLE-READY-DOMINIO", "G6-TABLE-READY-FAIXA",
    ]
    assert {e["ticket"] for e in out["exceptions"]} == {
        "G6-TABLE-READY-DOMINIO", "G6-TABLE-READY-FAIXA",
    }
    assert all(e["owner"] == "ciencia/dados" for e in out["exceptions"])
    assert out["checks"]["no_blockers"] is True
    assert out["checks"]["legacy_ready_table_untouched"] is True
    assert out["policy"]["legacy_table_untouched"] is True
    assert out["policy"]["mrv_complete"] is False
    assert out["summary"]["ready_findings"]["n_findings"] == 3
    assert out["inputs"]["sweep.json"]["sha256"] == "b" * 64


def test_g6_assessment_reverts_to_partial_on_fail_unclassified_or_unowned():
    sweep, triage, table_sweep, findings = _fixtures()

    sweep_fail = copy.deepcopy(sweep)
    sweep_fail["by_status"]["fail"] = 1
    out = build_g6_assessment(sweep_fail, triage, table_sweep, findings)
    assert out["status"] == "parcial"
    assert "raster_sweep_fail_present" in out["blockers"]

    triage_bad = copy.deepcopy(triage)
    triage_bad["n_anomalies"] = 1
    triage_bad["items"][0]["expected"] = False
    out = build_g6_assessment(sweep, triage_bad, table_sweep, findings)
    assert out["status"] == "parcial"
    assert "raster_triage_anomalies_present" in out["blockers"]

    table_bad = copy.deepcopy(table_sweep)
    table_bad["triage"]["unexpected_findings"] = [{"flag": "x"}]
    out = build_g6_assessment(sweep, triage, table_bad, findings)
    assert out["status"] == "parcial"
    assert "table_sweep_unexpected_findings" in out["blockers"]

    findings_changed = copy.deepcopy(findings)
    findings_changed["summary"]["tables_unchanged"] = False
    out = build_g6_assessment(sweep, triage, table_sweep, findings_changed)
    assert out["status"] == "parcial"
    assert "ready_tables_changed" in out["blockers"]

    findings_v3 = copy.deepcopy(findings)
    findings_v3["summary"]["v3_n_above_600"] = 1
    out = build_g6_assessment(sweep, triage, table_sweep, findings_v3)
    assert out["status"] == "parcial"
    assert "v3_has_values_above_600" in out["blockers"]

    findings_mismatch = copy.deepcopy(findings)
    findings_mismatch["summary"]["by_flag"] = {"acima_faixa": 1}
    out = build_g6_assessment(sweep, triage, table_sweep, findings_mismatch)
    assert out["status"] == "parcial"
    assert "ready_findings_vs_table_sweep_mismatch" in out["blockers"]
