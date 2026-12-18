import copy

import pytest

from biomass_model.validation.r06_status import build_r06_status_report


def _payloads():
    ledger = {
        "schema_version": "r06_block_ledger_v2",
        "blocks": [
            {"source_id": "I22", "deadline": "2027-01-31"},
            {"source_id": "I20", "deadline": "2027-01-31"},
            {"source_id": "I07", "deadline": "2027-02-10"},
        ],
    }
    retry = {
        "schema_version": "r06_retry_readonly_v1",
        "date": "2026-12-18",
        "new_coordinates_or_eligible_data": False,
    }
    packets = {
        "schema_version": "r06_contact_packets_v2",
        "n_packets": 3,
        "data_acquired_claimed": False,
    }
    runner = {
        "schema_version": "g2_acceptance_runner_v1",
        "status": "blocked",
        "g2_closed": False,
        "n_eligible": 0,
        "failures": ["temporal_not_evaluated"],
    }
    dossier = {
        "schema_version": "r13_r09_dossier_v1",
        "status": "blocked_without_real_data",
        "ready_for_signoff": False,
    }
    hashes = {
        "ledger_v2": {"path": "ledger.json", "sha256": "a" * 64},
        "retry": {"path": "retry.json", "sha256": "b" * 64},
        "packets": {"path": "packets.json", "sha256": "c" * 64},
        "runner": {"path": "runner.json", "sha256": "d" * 64},
        "dossier": {"path": "dossier.json", "sha256": "e" * 64},
    }
    return ledger, retry, packets, runner, dossier, hashes


def test_r06_status_initial_blocked_and_change_detection_rules():
    ledger, retry, packets, runner, dossier, hashes = _payloads()
    before = copy.deepcopy((ledger, retry, packets, runner, dossier, hashes))
    report = build_r06_status_report(
        ledger_v2=ledger, retry=retry, packets=packets, runner=runner,
        dossier=dossier, source_hashes=hashes, date="2026-12-18",
    )
    assert (ledger, retry, packets, runner, dossier, hashes) == before
    assert report["schema_version"] == "r06_status_v1"
    assert report["status"] == "blocked_waiting_real_data"
    assert report["g2_closed"] is False
    assert report["data_acquired_claimed"] is False
    assert report["change_detection"]["status_action"] == "initial_status"
    assert report["change_detection"]["should_write_new_version"] is True
    assert report["milestones"]["M1"]["status"] == "blocked"
    assert report["milestones"]["M2"]["status"] == "blocked"
    assert report["milestones"]["M3"]["status"] == "blocked"
    assert report["milestones"]["M4"]["status"] == "not_started"
    assert report["milestones"]["M5"]["status"] == "not_started"
    assert report["milestones"]["deadlines_by_date"] == {
        "2027-01-31": ["I20", "I22"],
        "2027-02-10": ["I07"],
    }
    assert report["last_retry"]["new_coordinates_or_eligible_data"] is False

    # mesma entrada: nao gera nova versao
    same = build_r06_status_report(
        ledger_v2=ledger, retry=retry, packets=packets, runner=runner,
        dossier=dossier, source_hashes=hashes, previous_status=report,
    )
    assert same["change_detection"]["change_detected"] is False
    assert same["change_detection"]["should_write_new_version"] is False
    assert same["change_detection"]["status_action"] == "no_change_no_new_status"

    # refresh pedido pelo dono com mesma entrada
    refreshed = build_r06_status_report(
        ledger_v2=ledger, retry=retry, packets=packets, runner=runner,
        dossier=dossier, source_hashes=hashes, previous_status=report,
        owner_requested=True,
    )
    assert refreshed["change_detection"]["should_write_new_version"] is True
    assert refreshed["change_detection"]["status_action"] == "owner_requested_refresh"

    # mudanca real: retry em data nova com dados -> atualiza e aciona Passo 31
    retry_new = copy.deepcopy(retry)
    retry_new["date"] = "2026-12-19"
    retry_new["new_coordinates_or_eligible_data"] = True
    hashes_new = copy.deepcopy(hashes)
    hashes_new["retry"]["sha256"] = "f" * 64
    changed = build_r06_status_report(
        ledger_v2=ledger, retry=retry_new, packets=packets, runner=runner,
        dossier=dossier, source_hashes=hashes_new, previous_status=report,
    )
    assert changed["change_detection"]["change_detected"] is True
    assert changed["change_detection"]["should_write_new_version"] is True
    assert changed["change_detection"]["status_action"] == "update_status_new_version"
    assert changed["status"] == "data_arrived_pending_intake_and_g2"
    assert changed["milestones"]["M1"]["status"] == "data_arrived_pending_intake"
    assert changed["g2_closed"] is False
    assert "Passo 31" in changed["next_trigger"]


def test_r06_status_rejects_claimed_acquired_data_without_raw_hash():
    ledger, retry, packets, runner, dossier, hashes = _payloads()
    packets = copy.deepcopy(packets)
    packets["data_acquired_claimed"] = True
    with pytest.raises(ValueError, match="sem hash de bruto"):
        build_r06_status_report(
            ledger_v2=ledger, retry=retry, packets=packets, runner=runner,
            dossier=dossier, source_hashes=hashes,
        )
