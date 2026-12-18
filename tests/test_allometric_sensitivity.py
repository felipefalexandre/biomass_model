import numpy as np
import pandas as pd
import pytest

from biomass_model.allometry.sensitivity import (
    classify_registry_equations,
    run_tree_sensitivity,
)


def _registry_df():
    cols = [
        "equation_id", "tipo", "status", "uso", "requer_dap", "requer_h",
        "requer_wd", "d_min_cm", "d_max_cm", "unidade_agb", "versao",
    ]
    rows = [
        {
            "equation_id": "AGB_Chave_2005_moist", "tipo": "padrao_pantropical",
            "status": "padrao", "uso": "checagem_de_consistencia",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "d_min_cm": 5.0, "d_max_cm": np.nan, "unidade_agb": "Mg/arvore",
            "versao": "2026-11-30",
        },
        {
            "equation_id": "AGB_palmeira_ORNL", "tipo": "equacao_palmeira",
            "status": "padrao", "uso": "calculo_agb",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "d_min_cm": 0.0, "d_max_cm": np.nan, "unidade_agb": "Mg/arvore",
            "versao": "2026-11-30",
        },
        {
            "equation_id": "AGB_pendente_coef", "tipo": "padrao_pantropical",
            "status": "pendente_coeficientes", "uso": "calculo_agb",
            "requer_dap": True, "requer_h": False, "requer_wd": False,
            "d_min_cm": 5.0, "d_max_cm": np.nan, "unidade_agb": "Mg/arvore",
            "versao": "2026-11-30",
        },
        {
            "equation_id": "AGB_Chave_2005_3var", "tipo": "padrao_pantropical",
            "status": "padrao", "uso": "checagem_de_consistencia",
            "requer_dap": True, "requer_h": True, "requer_wd": True,
            "d_min_cm": 5.0, "d_max_cm": np.nan, "unidade_agb": "Mg/arvore",
            "versao": "2026-11-30",
        },
    ]
    return pd.DataFrame(rows, columns=cols)


def test_registry_executable_and_pending_equations_blocked():
    plan = classify_registry_equations(_registry_df())
    assert set(plan["validation"]["executable_equations"]) == {
        "AGB_Chave_2014", "AGB_Chave_2005_moist", "AGB_Chave_2005_3var",
        "AGB_palmeira_ORNL", "AGB_liana_ORNL",
    }
    assert plan["n_executable"] == 3
    assert {e["equation_id"] for e in plan["executable"]} == {
        "AGB_Chave_2005_moist", "AGB_palmeira_ORNL", "AGB_Chave_2005_3var",
    }
    blocked = {b["equation_id"]: b for b in plan["blocked"]}
    assert blocked["AGB_pendente_coef"]["reason"] == "pendente_coeficientes"
    assert set(blocked) == {"AGB_pendente_coef"}


def test_tree_sensitivity_domain_palm_and_missing_height_wd_blocks_3var():
    frame = pd.DataFrame({
        "plot_id": ["p1", "p1", "p1", "p2", "p2"],
        "dap_cm": [20.0, 30.0, 5.0, 25.0, np.nan],
        "group": ["tree", "tree", "tree", "palm", "tree"],
        "area_ha": [0.25] * 5,
    })
    before = frame.copy()
    out = run_tree_sensitivity(
        frame, dap_col="dap_cm", group_col="group", plot_col="plot_id",
        area_col="area_ha", min_dap_cm=10.0, dataset_label="fixture",
    )
    assert frame.equals(before)
    assert out["dataset"] == "fixture"
    counts = out["domain"]["counts"]
    assert counts == {
        "n_total": 5, "n_in_domain": 3, "n_below_min_cm": 1,
        "n_invalid_dap": 1,
    }
    assert out["domain"]["group_counts"] == {"palm": 1, "tree": 2}
    assert set(out["equations_executed"]) == {
        "AGB_Chave_2005_moist", "AGB_palmeira_ORNL",
    }
    assert out["primary_total_mg"] > 0
    assert out["alternative_all_moist_total_mg"] > 0
    assert out["alternative_all_moist_total_mg"] != out["primary_total_mg"]
    assert out["three_var"]["executed"] is False
    reasons = ";".join(out["three_var"]["reasons"])
    assert "height_total_missing" in reasons
    assert "wood_density_missing" in reasons
    blocked = {b["equation_id"]: b["reason"] for b in out["blocked_equations"]}
    assert set(blocked) == {"AGB_Chave_2005_3var", "AGB_Chave_2014"}
    assert all("height_total_missing" in r and "wood_density_missing" in r
               for r in blocked.values())
    assert out["by_dap_class"]
    assert out["plot_level"]["n_plots"] == 2
    assert len(out["plot_level"]["plots"]) == 2
    assert out["limitations"]
