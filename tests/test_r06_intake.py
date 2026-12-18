import hashlib
import json

import numpy as np
import pandas as pd

from biomass_model.validation.r06_intake import (
    build_dryrun_pre_intake_report,
    run_intake,
)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _checklist(path, source_id="I22"):
    pd.DataFrame([{
        "source_id": source_id,
        "source": "fixture_source",
        "status": "teste",
        "eligibility": "teste",
        "recommended_role": "teste",
        "blockers": "",
        "parcel_support_ha": "0.5 ha",
        "spatial_accuracy": "10 m",
        "height_available": "sim",
        "wood_density_available": "sim",
        "year_range": "2019",
        "provenance_license": "CC BY 4.0",
    }]).to_csv(path, index=False)
    return path


def _observations(
    path, *, n_amazon=30, n_cerrado=30, year=2019, area=0.5,
    accuracy=10.0, decimals=6.0, has_height=True, has_wd=True,
    tree_reproducible=False,
):
    rows = []
    total = int(n_amazon + n_cerrado)
    for i in range(total):
        biome = "Amazônia" if i < n_amazon else "Cerrado"
        rows.append({
            "observation_id": f"obs{i}",
            "source": "S1" if i % 2 == 0 else "S2",
            "biome": biome,
            "year": int(year),
            "reference_date": f"{int(year)}-01-01",
            "lon": -50.0 - 0.01 * i,
            "lat": -15.0 - 0.01 * i,
            "support_area_ha": float(area),
            "agb_mg_ha": float(100.0 + 0.5 * i),
            "mapbiomas_class": 3,
            "allometric_equation": "Chave2005",
            "biomass_definition": "aboveground woody biomass",
            "independent": True,
            "used_in_fit": False,
            "location_accuracy_m": float(accuracy),
            "coord_decimals": float(decimals),
            "has_height": bool(has_height),
            "has_wood_density": bool(has_wd),
            "tree_reproducible": bool(tree_reproducible),
            "is_holdout_i08": False,
            "crs": "EPSG:4326",
            "f1": float(1.0 + 0.1 * i),
            "f2": float(np.sin(i / 3.0) + 2.0),
        })
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def _ledger_v2(path, source_id="I22"):
    path.write_text(json.dumps({
        "schema_version": "r06_block_ledger_v2",
        "date": "2026-12-18",
        "blocks": [{
            "source_id": source_id,
            "owner": "ciencia/dados",
            "deadline": "2027-01-31",
            "prefilled_ceos_checklist": {"area_ha": ">=0.25"},
        }],
        "g2_state": {"status": "draft", "g2_closed": False, "n_eligible": 0},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _valid_tree_metadata(raw_path):
    return {
        "tree_file_sha256": _sha(raw_path),
        "equation": {
            "name": "Chave2005", "version": "2005",
            "executable": True, "source": "Chave et al. 2005",
        },
        "wood_density": {"source": "GWDD", "rank": "genus"},
        "height_imputation": {"method": "medicao_direta"},
        "plot_aggregation_rule": "soma_agb_por_parcela/area",
    }


def test_r06_intake_blocked_fixture_and_dry_run_do_not_close_or_write_ledger(tmp_path):
    raw = tmp_path / "raw_notes.txt"
    raw.write_text("bruto de fixture", encoding="utf-8")
    checklist = _checklist(tmp_path / "checklist.csv")
    obs = _observations(
        tmp_path / "blocked_obs.csv", n_amazon=3, n_cerrado=3,
        year=2014, area=0.1, accuracy=100.0, decimals=1.0,
        has_height=False, has_wd=False,
    )
    ledger_v2 = _ledger_v2(tmp_path / "ledger_v2.json")
    v2_before = _sha(ledger_v2)
    v3_out = tmp_path / "ledger_v3.json"
    report_path = tmp_path / "intake_blocked.json"
    report = run_intake(
        source_id="I22", observations_path=obs, map_year=2019,
        raw_files=[raw], checklist_csv=checklist,
        feature_cols=("f1", "f2"), real_data_confirmed=True, dry_run=True,
        ledger_v2_path=ledger_v2, ledger_v3_path=v3_out,
        report_path=report_path, date="2026-12-18", seed=0,
        n_estimators=5,
    )
    assert report["schema_version"] == "r06_intake_v1"
    assert report["mode"] == "dry_run"
    assert report["dry_run"] is True
    assert report["real_data_confirmed_effective"] is False
    assert report["status"] == "blocked"
    assert report["g2_closed"] is False
    assert report["stage_failures"] == []
    runner = report["stages"]["g2_acceptance_runner_v1"]["result"]
    assert runner["status"] == "blocked"
    assert runner["g2_closed"] is False
    assert runner["n_eligible"] == 0
    assert runner["checks"]["real_data_confirmed"] is False
    assert "temporal_not_evaluated" in runner["failures"]
    assert report["ledger"]["v3_written"] is False
    assert v3_out.exists() is False
    assert _sha(ledger_v2) == v2_before
    assert report_path.exists()
    assert set(report["stage_hashes"]) == {
        "raw_sha256", "ceos_source_checklist_v1",
        "canonical_ingestion_tree_source_v1", "loso_source_eval",
        "g2_acceptance_runner_v1",
    }
    assert all(len(h) == 64 for h in report["stage_hashes"].values())
    assert report["stages"]["raw_sha256"]["files"][0]["sha256"] == _sha(raw)
    assert report["stages"]["ceos_source_checklist_v1"]["payload"]["protocol"] == (
        "ceos_source_checklist_v1"
    )
    assert report["stages"]["loso_source_eval"]["summary"]["n_folds"] == 2
    assert report["stages"]["loso_source_eval"]["summary"]["leakage_checks"][
        "preprocess_fit_on_train_only"
    ] is True


def test_r06_intake_closed_fixture_with_real_data_confirmation_and_ledger_v3(tmp_path):
    raw = tmp_path / "tree_census_fixture.csv"
    raw.write_text("plot,agb\np1,10\n", encoding="utf-8")
    checklist = _checklist(tmp_path / "checklist.csv")
    obs = _observations(
        tmp_path / "closed_obs.csv", n_amazon=30, n_cerrado=30,
        year=2019, area=0.5, accuracy=10.0, decimals=6.0,
        has_height=False, has_wd=False, tree_reproducible=False,
    )
    tree_meta = _valid_tree_metadata(raw)
    ledger_v2 = _ledger_v2(tmp_path / "ledger_v2.json")
    v2_before = _sha(ledger_v2)
    v3_out = tmp_path / "ledger_v3.json"
    report_path = tmp_path / "intake_closed.json"
    report = run_intake(
        source_id="I22", observations_path=obs, map_year=2019,
        raw_files=[raw], checklist_csv=checklist, tree_metadata=tree_meta,
        feature_cols=("f1", "f2"), real_data_confirmed=True, dry_run=False,
        ledger_v2_path=ledger_v2, ledger_v3_path=v3_out,
        report_path=report_path, date="2026-12-18", seed=0,
        n_estimators=5,
    )
    assert report["stage_failures"] == []
    assert report["real_data_confirmed_effective"] is True
    assert report["status"] == "closed"
    assert report["g2_closed"] is True
    runner = report["stages"]["g2_acceptance_runner_v1"]["result"]
    assert runner["status"] == "closed"
    assert runner["g2_closed"] is True
    assert runner["n_eligible"] == 60
    assert runner["by_stratum"]["Amazônia"]["n_eligible"] == 30
    assert runner["by_stratum"]["Cerrado"]["n_eligible"] == 30
    ingestion = report["stages"]["canonical_ingestion_tree_source_v1"]
    assert ingestion["tree_source"]["valid"] is True
    assert ingestion["tree_source"]["tree_reproducible"] is True
    assert ingestion["tree_reproducible_rows"] == 60
    assert report["ledger"]["v3_written"] is True
    assert v3_out.exists()
    assert _sha(ledger_v2) == v2_before
    v3 = json.loads(v3_out.read_text(encoding="utf-8"))
    assert v3["schema_version"] == "r06_block_ledger_v3"
    assert v3["previous_version"]["sha256"] == v2_before
    block = v3["blocks"][0]
    assert block["source_id"] == "I22"
    assert block["intake"]["intake_status"] == "closed"
    assert block["intake"]["g2_closed"] is True
    assert block["intake"]["runner"]["g2_closed"] is True
    assert block["intake"]["checklist_sha256"] == _sha(checklist)
    assert block["intake"]["raw_files"][0]["sha256"] == _sha(raw)
    assert v3["g2_state"]["g2_closed"] is True
    assert v3["g2_state"]["status"] == "closed"
    assert v3["g2_state"]["promotion_eligible"] is False

    # mesma fixture em dry-run não fecha G2 nem escreve ledger v3
    v3_dry = tmp_path / "ledger_v3_dry.json"
    dry_report = run_intake(
        source_id="I22", observations_path=obs, map_year=2019,
        raw_files=[raw], checklist_csv=checklist, tree_metadata=tree_meta,
        feature_cols=("f1", "f2"), real_data_confirmed=True, dry_run=True,
        ledger_v2_path=ledger_v2, ledger_v3_path=v3_dry,
        date="2026-12-18", seed=0, n_estimators=5,
    )
    assert dry_report["status"] == "blocked"
    assert dry_report["g2_closed"] is False
    assert "real_data_not_confirmed" in dry_report["stages"][
        "g2_acceptance_runner_v1"
    ]["result"]["failures"]
    assert v3_dry.exists() is False
    assert _sha(ledger_v2) == v2_before


def test_r06_intake_invalid_tree_source_blocks_fail_closed(tmp_path):
    raw = tmp_path / "raw.txt"
    raw.write_text("bruto", encoding="utf-8")
    checklist = _checklist(tmp_path / "checklist.csv")
    obs = _observations(
        tmp_path / "obs.csv", year=2019, area=0.5, accuracy=10.0,
        has_height=True, has_wd=True, tree_reproducible=False,
    )
    bad_meta = _valid_tree_metadata(raw)
    bad_meta["equation"] = {"name": "Chave2005", "version": "2005",
                            "executable": False, "source": "x"}
    report = run_intake(
        source_id="I22", observations_path=obs, map_year=2019,
        raw_files=[raw], checklist_csv=checklist, tree_metadata=bad_meta,
        feature_cols=("f1", "f2"), real_data_confirmed=True, dry_run=False,
        date="2026-12-18", seed=0, n_estimators=5,
    )
    assert report["status"] == "blocked"
    assert report["g2_closed"] is False
    assert "tree_source_v1_invalid" in report["stage_failures"]
    runner = report["stages"]["g2_acceptance_runner_v1"]["result"]
    assert runner["status"] == "blocked"
    assert runner["g2_closed"] is False
    assert runner["intake_stage_failures"] == report["stage_failures"]

    # tree_reproducible=true sem tree_source_v1 válido também bloqueia
    obs2 = _observations(
        tmp_path / "obs_tree_rep.csv", year=2019, area=0.5, accuracy=10.0,
        has_height=False, has_wd=False, tree_reproducible=True,
    )
    report2 = run_intake(
        source_id="I22", observations_path=obs2, map_year=2019,
        raw_files=[raw], checklist_csv=checklist,
        feature_cols=("f1", "f2"), real_data_confirmed=True, dry_run=False,
        date="2026-12-18", seed=0, n_estimators=5,
    )
    assert report2["status"] == "blocked"
    assert report2["g2_closed"] is False
    assert "tree_reproducible_sem_tree_source_v1_valido" in report2["stage_failures"]


def test_r06_dryrun_pre_intake_report_references_ledger_and_runner(tmp_path):
    ledger_v2 = _ledger_v2(tmp_path / "ledger_v2.json")
    loso = tmp_path / "loso.json"
    loso.write_text(json.dumps({"schema_version": "loso_eval_v1"}), encoding="utf-8")
    acceptance = tmp_path / "acceptance.json"
    acceptance.write_text(json.dumps({
        "status": "blocked", "g2_closed": False,
        "promotion_eligible": False, "n_eligible": 0,
        "failures": ["temporal_not_evaluated"],
    }), encoding="utf-8")
    out = tmp_path / "dryrun.json"
    report = build_dryrun_pre_intake_report(
        ledger_v2_path=ledger_v2, loso_path=loso,
        acceptance_path=acceptance, date="2026-12-18", report_path=out,
    )
    assert report["schema_version"] == "r06_intake_v1"
    assert report["mode"] == "dry_run_pre_intake_sem_fonte"
    assert report["dry_run"] is True
    assert report["status"] == "blocked"
    assert report["g2_closed"] is False
    assert report["stage_failures"] == ["no_new_source_data_received"]
    assert report["ledger"]["v2_sha256"] == _sha(ledger_v2)
    assert report["ledger"]["v3_written"] is False
    assert report["stages"]["g2_acceptance_runner_v1"]["result"]["status"] == "blocked"
    assert report["stages"]["g2_acceptance_runner_v1"]["result_sha256"] == _sha(
        acceptance
    )
    assert out.exists()
    assert all(len(h) == 64 for h in report["stage_hashes"].values())

def test_r06_contact_packets_cover_all_ledger_blocks_without_claiming_data():
    import hashlib
    from pathlib import Path
    from biomass_model.validation.r06_intake import build_contact_packets

    ledger_path = Path("data/reference/validation/r06_block_ledger_v2.json")
    before = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    payload = build_contact_packets(ledger_path, date="2026-12-18")
    after = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    assert before == after
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    ledger_ids = [str(b["source_id"]) for b in ledger["blocks"]]
    assert payload["schema_version"] == "r06_contact_packets_v2"
    assert payload["n_sources"] == 10
    assert payload["n_packets"] == 10
    assert payload["source_ids"] == ledger_ids
    assert payload["source_ledger"]["sha256"] == before
    assert payload["source_ledger"]["n_blocks"] == 10
    assert payload["data_acquired_claimed"] is False
    assert payload["blocked_status"] is True
    blocks = {str(b["source_id"]): b for b in ledger["blocks"]}
    required_fields = {"coords", "area_ha", "height", "wood_density",
                       "period", "license", "independent"}
    for packet in payload["packets"]:
        sid = packet["source_id"]
        block = blocks[sid]
        assert packet["status"] == "blocked_aguardando_dados"
        assert packet["data_acquired"] is False
        assert packet["owner"] == block["owner"]
        assert packet["deadline"] == block["deadline"]
        assert packet["license"] == block["license"]
        assert packet["prefilled_ceos_checklist"] == block["prefilled_ceos_checklist"]
        assert required_fields <= {f["field"] for f in packet["required_fields"]}
        assert required_fields <= {f["field"] for f in packet["missing_fields"]}
        assert all(f["rule"] for f in packet["missing_fields"])
        assert packet["request_template"]
        assert "tools/r06_intake.py" in packet["ingestion_command"]
        assert f"--source-id {sid}" in packet["ingestion_command"]
        assert "--ledger-v3" in packet["ingestion_command"]
        assert packet["real_data_confirmed_required_for_close"] is True
        assert packet["follow_up"]["status"] == "not_sent"
        assert packet["follow_up"]["sent_at"] is None
        assert packet["follow_up"]["response_at"] is None
        assert packet["follow_up"]["response_hash"] is None
    assert payload["tracking_policy"].startswith("follow_up iniciado como not_sent")

def test_r06_monitoring_decision_rules_for_dates_and_new_data():
    from biomass_model.validation.r06_intake import r06_monitoring_decision

    same = r06_monitoring_decision(
        "2026-12-18", "2026-12-18",
        new_coordinates_or_eligible_data=True,
    )
    assert same["action"] == "skip_not_new_date"
    assert same["is_new_date"] is False
    assert same["should_run_retry"] is False
    assert same["should_write_ledger"] is False
    assert same["should_update_contact_packets"] is False

    older = r06_monitoring_decision(
        "2026-12-17", "2026-12-18",
        new_coordinates_or_eligible_data=False,
    )
    assert older["action"] == "skip_not_new_date"
    assert older["should_run_retry"] is False

    no_change = r06_monitoring_decision(
        "2026-12-19", "2026-12-18",
        new_coordinates_or_eligible_data=False,
    )
    assert no_change["action"] == "run_retry_no_change"
    assert no_change["should_run_retry"] is True
    assert no_change["should_write_ledger"] is False
    assert no_change["should_update_contact_packets"] is False
    assert no_change["record_as"] == "retry_sem_mudanca"

    new_source = r06_monitoring_decision(
        "2026-12-19", "2026-12-18",
        new_coordinates_or_eligible_data=True,
    )
    assert new_source["action"] == "run_retry_and_intake_new_source"
    assert new_source["should_run_retry"] is True
    assert new_source["should_write_ledger"] is True
    assert new_source["should_update_contact_packets"] is True
    assert "Passo 27" in new_source["next_step"]
    assert "nunca sobrescrever v2" in new_source["ledger_target"]
