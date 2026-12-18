from biomass_model.backlog_feasibility import (
    PILOT_GATES,
    assess_backlog_feasibility,
)


def _probe(**overrides):
    probe = {
        "checked_offline_only": True,
        "network_not_used": True,
        "credentials_not_read": True,
        "sits_python_available": False,
        "r_sits_available": False,
        "torch_available": False,
        "tensorflow_available": False,
        "sklearn_available": True,
        "cubes_accessible_without_account": "unknown",
        "embedding_packages_available": False,
    }
    probe.update(overrides)
    return probe


def test_backlog_feasibility_absent_viability_is_unknown_and_blocked():
    report = assess_backlog_feasibility(probe=_probe(), date="2026-12-18")
    assert report["schema_version"] == "backlog_feasibility_v1"
    assert report["status"] == "blocked"
    assert report["no_external_data_downloaded"] is True
    assert report["no_training_executed"] is True
    assert report["registry_changed"] is False
    assert report["summary"]["any_ok_claimed"] is False
    assert report["summary"]["any_pilot_allowed"] is False
    assert report["pilot_plan"]["executed"] is False
    assert report["pilot_plan"]["gates"] == PILOT_GATES
    assert len(report["pilot_plan"]["gates"]) == 5
    assert report["items"]["R-18"]["status"] == "blocked"
    assert report["items"]["R-18"]["viability"]["sits_runtime"] == "absent"
    assert report["items"]["R-18"]["viability"][
        "cubes_accessible_without_account"
    ] == "unknown"
    assert report["items"]["R-19"]["status"] == "blocked"
    assert report["items"]["R-19"]["viability"]["embedding_packages"] == "absent"
    assert report["items"]["R-19"]["viability"]["external_partitions"] == "unknown"
    assert report["items"]["R-10"]["status"] == "blocked_external_decision"
    assert report["items"]["R-10"]["viability"][
        "external_herbaceous_source"
    ] == "unknown"
    for item in report["items"].values():
        assert item["status"] != "ok"
        assert item["pilot_allowed"] is False


def test_backlog_feasibility_available_runtime_still_blocked_without_gates():
    probe = _probe(
        sits_python_available=True,
        r_sits_available=True,
        torch_available=True,
        embedding_packages_available=True,
        cubes_accessible_without_account="available",
        herbaceous_source_documented=True,
    )
    blocked = assess_backlog_feasibility(probe=probe, g2_closed=False,
                                         owner_decision_registered=False)
    assert blocked["dependencies"]["met"] is False
    assert blocked["items"]["R-18"]["status"] == "blocked"
    assert blocked["items"]["R-19"]["status"] == "blocked"
    assert blocked["items"]["R-10"]["status"] == "blocked_external_decision"
    assert blocked["summary"]["any_ok_claimed"] is False

    viable = assess_backlog_feasibility(
        probe=probe, g2_closed=True, owner_decision_registered=True,
    )
    assert viable["items"]["R-18"]["status"] == "viable_pending_owner_go"
    # R-19 permanece bloqueado: particoes externas seguem unknown
    assert viable["items"]["R-19"]["status"] == "blocked"
    assert viable["items"]["R-19"]["viability"]["external_partitions"] == "unknown"
    assert viable["items"]["R-10"]["status"] == "viable_pending_owner_go"
    assert all(it["status"] != "ok" for it in viable["items"].values())
    assert viable["pilot_plan"]["executed"] is False
    assert all(
        it["pilot_allowed"] is False
        for it in viable["items"].values()
    )
