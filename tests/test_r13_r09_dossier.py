import copy

from biomass_model.validation.r13_r09_dossier import build_r13_r09_dossier


def _blocked_g2():
    return {
        "schema_version": "g2_acceptance_runner_v1",
        "status": "blocked",
        "g2_closed": False,
        "promotion_eligible": False,
        "n_eligible": 0,
        "by_stratum": {
            "Amazônia": {"n_total": 89, "n_eligible": 0, "required": 30},
            "Cerrado": {"n_total": 50, "n_eligible": 0, "required": 30},
        },
        "failures": [
            "temporal_not_evaluated",
            "stratum_Amazônia_count_0_lt_30",
            "stratum_Cerrado_count_0_lt_30",
        ],
        "checks": {
            "temporal_evaluated": False,
            "real_data_confirmed": False,
            "criteria_met": False,
        },
    }


def _closed_g2():
    return {
        "schema_version": "g2_acceptance_runner_v1",
        "status": "closed",
        "g2_closed": True,
        "promotion_eligible": False,
        "n_eligible": 60,
        "by_stratum": {
            "Amazônia": {"n_total": 30, "n_eligible": 30, "required": 30},
            "Cerrado": {"n_total": 30, "n_eligible": 30, "required": 30},
        },
        "failures": [],
        "checks": {
            "temporal_evaluated": True,
            "real_data_confirmed": True,
            "criteria_met": True,
        },
    }


def _r09():
    return {
        "independent_sites": True,
        "holdout_i08_excluded": True,
        "methods": ["cv_plus", "grouped_conformal"],
        "by_stratum": {
            "Amazônia": {
                "n": 30, "coverage_ic90": 0.90, "width_mean": 120.0,
                "method": "cv_plus",
            },
            "Cerrado": {
                "n": 30, "coverage_ic90": 0.88, "width_mean": 95.0,
                "method": "grouped_conformal",
            },
        },
    }


def _r13():
    return {
        "n_independent_plots": 30,
        "independent_sites": True,
        "holdout_i08_excluded": True,
        "stock_sum_check_matches": True,
        "stock_total_mg": 12345.6,
        "ic90_total_mg": [11000.0, 14000.0],
        "components_d_t10": {
            "used": ["model", "spatial_block_bootstrap"],
            "excluded": ["reference_alometry"],
            "declared": True,
        },
    }


def test_dossier_blocked_without_real_data_and_no_signature():
    g2 = _blocked_g2()
    before = copy.deepcopy(g2)
    out = build_r13_r09_dossier(
        g2_runner=g2,
        source_hashes={"protocol.json": {"sha256": "a" * 64}},
        date="2026-12-18",
    )
    assert g2 == before
    assert out["schema_version"] == "r13_r09_dossier_v1"
    assert out["status"] == "blocked_without_real_data"
    assert out["ready_for_signoff"] is False
    assert out["signed"] is False
    assert out["acceptance_decision_taken"] is False
    assert out["no_acceptance_number_produced"] is True
    assert out["d_t17_active"] is True
    assert out["checks"]["g2_ready"] is False
    assert "g2_final_closed_real_data" in out["pending_fields"]
    assert "g2_temporal_not_evaluated" in out["pending_fields"]
    assert "r09_metrics_missing" in out["pending_fields"]
    assert "r13_product_validation_missing" in out["pending_fields"]
    assert out["r09"]["metrics"] is None
    assert out["r13"]["product_validation"] is None
    assert out["gates"]["retrain_allowed"] is False
    assert out["gates"]["promotion_possible"] is False
    assert out["gates"]["r17_reevaluation_allowed"] is False
    assert out["d_t7_acceptance_optional"] is None
    assert out["inputs"]["protocol.json"]["sha256"] == "a" * 64


def test_dossier_complete_fixture_ready_for_signoff_without_signing():
    out = build_r13_r09_dossier(
        g2_runner=_closed_g2(), r09_metrics=_r09(), r13_product=_r13(),
        d_t7_acceptance={"schema_version": "d_t7_acceptance_v1",
                         "signed_by": None, "signed_at": None},
        date="2026-12-18",
    )
    assert out["status"] == "ready_for_signoff"
    assert out["ready_for_signoff"] is True
    assert out["signed"] is False
    assert out["acceptance_decision_taken"] is False
    assert out["no_acceptance_number_produced"] is True
    assert out["pending_fields"] == []
    assert out["checks"]["g2_ready"] is True
    assert out["checks"]["r09_ready"] is True
    assert out["checks"]["r13_ready"] is True
    assert out["checks"]["acceptance_metrics_complete"] is True
    assert out["r09"]["metrics"]["by_stratum"]["Amazônia"]["n"] == 30
    assert out["r13"]["product_validation"]["stock_sum_check_matches"] is True
    assert out["gates"]["r17_reevaluation_allowed"] is True
    assert out["gates"]["retrain_allowed"] is False
    assert out["gates"]["promotion_possible"] is False
    assert out["d_t7_acceptance_optional"]["provided"] is True


def test_dossier_partial_requirements_keeps_pending_when_g2_closed():
    r09_bad = copy.deepcopy(_r09())
    r09_bad["by_stratum"]["Amazônia"]["coverage_ic90"] = 0.50
    r09_bad["by_stratum"]["Cerrado"]["n"] = 10
    r13_bad = copy.deepcopy(_r13())
    r13_bad["stock_sum_check_matches"] = False
    out = build_r13_r09_dossier(
        g2_runner=_closed_g2(), r09_metrics=r09_bad, r13_product=r13_bad,
    )
    assert out["status"] == "pending_requirements"
    assert out["ready_for_signoff"] is False
    assert "r09_stratum_Amazônia_coverage_out_of_85_95" in out["pending_fields"]
    assert "r09_stratum_Cerrado_n_lt_30" in out["pending_fields"]
    assert "r13_stock_sum_check_not_matched" in out["pending_fields"]
    assert out["gates"]["r17_reevaluation_allowed"] is True
