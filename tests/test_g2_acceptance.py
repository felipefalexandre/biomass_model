import numpy as np
import pandas as pd

from biomass_model.validation.g2_acceptance import (
    G2_ACCEPTANCE_SCHEMA_VERSION,
    evaluate_g2_acceptance,
)


def _loso():
    return {
        "schema_version": "loso_eval_v1",
        "n": 60,
        "n_oof": 60,
        "oof_coverage": 1.0,
        "overall": {"n": 60, "r2": 0.0, "rmse": 1.0, "mae": 1.0, "bias": 0.0},
        "by_source": {
            "S1": {"n_test": 30, "r2": 0.0, "rmse": 1.0, "mae": 1.0, "bias": 0.0},
            "S2": {"n_test": 30, "r2": 0.0, "rmse": 1.0, "mae": 1.0, "bias": 0.0},
        },
        "folds": [
            {"fold": 0, "held_out_source": "S1", "train_sources": ["S2"],
             "test_sources": ["S1"], "n_train": 30, "n_test": 30,
             "r2": 0.0, "rmse": 1.0, "mae": 1.0, "bias": 0.0},
            {"fold": 1, "held_out_source": "S2", "train_sources": ["S1"],
             "test_sources": ["S2"], "n_train": 30, "n_test": 30,
             "r2": 0.0, "rmse": 1.0, "mae": 1.0, "bias": 0.0},
        ],
        "leakage_checks": {
            "sources_disjoint": True,
            "preprocess_fit_on_train_only": True,
        },
    }


def _obs(n_per_biome=30, **overrides):
    rows = []
    for biome in ("Amazônia", "Cerrado"):
        for i in range(n_per_biome):
            row = {
                "plot_id": f"{'A' if biome == 'Amazônia' else 'C'}{i}",
                "source": "S1", "biome": biome, "year": 2019,
                "independent": True, "used_in_fit": False,
                "support_area_ha": 0.25,
                "location_accuracy_m": 10.0, "coord_decimals": 6,
                "has_height": True, "has_wood_density": True,
                "tree_reproducible": False, "is_holdout_i08": False,
            }
            row.update(overrides)
            rows.append(row)
    return pd.DataFrame(rows)


def _ceos(obs, *, temporal_checked=True, map_year=2019,
          ceos_level="full"):
    out = obs[["plot_id", "source"]].copy()
    out["ceos_level"] = ceos_level
    out["temporal_checked"] = temporal_checked
    out["map_year"] = map_year
    for col in (
        "criterion_metadata", "criterion_allometry", "criterion_definition",
        "criterion_area", "criterion_coords", "criterion_temporal",
    ):
        out[col] = True
    out["criterion_temporal"] = temporal_checked
    return out


def test_blocked_fixture_pre2017_no_temporal_evaluation():
    obs = _obs(year=2014, location_accuracy_m=np.nan, coord_decimals=np.nan,
               has_height=False, has_wood_density=False)
    ceos = _ceos(obs, temporal_checked=False, map_year=None,
                 ceos_level="conditional")
    out = evaluate_g2_acceptance(
        obs, ceos, _loso(), required_strata=("Amazônia", "Cerrado"),
        real_data_confirmed=True,
    )
    assert out["schema_version"] == G2_ACCEPTANCE_SCHEMA_VERSION
    assert out["status"] == "blocked"
    assert out["g2_closed"] is False
    assert "temporal_not_evaluated" in out["failures"]
    assert any("stratum_Amazônia_count_0_lt_30" in f for f in out["failures"])
    assert out["failures_by_source"]["S1"]["n_eligible"] == 0


def test_closed_synthetic_fixture_requires_real_data_confirmation():
    obs = _obs()
    ceos = _ceos(obs)
    closed = evaluate_g2_acceptance(
        obs, ceos, _loso(), required_strata=("Amazônia", "Cerrado"),
        real_data_confirmed=True,
    )
    assert closed["status"] == "closed"
    assert closed["g2_closed"] is True
    assert closed["n_eligible"] == 60
    assert closed["by_stratum"]["Amazônia"]["n_eligible"] == 30
    assert closed["by_stratum"]["Cerrado"]["n_eligible"] == 30
    dry = evaluate_g2_acceptance(
        obs, ceos, _loso(), required_strata=("Amazônia", "Cerrado"),
        real_data_confirmed=False,
    )
    assert dry["status"] == "blocked"
    assert dry["g2_closed"] is False
    assert "real_data_not_confirmed" in dry["failures"]


def test_holdout_i08_and_used_in_fit_never_close():
    obs = _obs()
    obs["source"] = "MARACA_PPBIO"
    obs["is_holdout_i08"] = True
    ceos = _ceos(obs)
    ceos["source"] = "MARACA_PPBIO"
    out = evaluate_g2_acceptance(
        obs, ceos, _loso(), required_strata=("Amazônia", "Cerrado"),
        real_data_confirmed=True,
    )
    assert out["status"] == "blocked"
    assert out["failures_by_source"]["MARACA_PPBIO"]["reasons"].get("holdout_i08", 0) == 60
    obs2 = _obs()
    obs2.loc[0, "used_in_fit"] = True
    ceos2 = _ceos(obs2)
    out2 = evaluate_g2_acceptance(
        obs2, ceos2, _loso(), required_strata=("Amazônia", "Cerrado"),
        real_data_confirmed=True,
    )
    assert out2["status"] == "blocked"
    assert out2["failures_by_source"]["S1"]["reasons"].get(
        "used_in_fit_or_not_independent", 0
    ) == 1
