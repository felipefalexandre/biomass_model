import pytest

from biomass_model.allometry.execution import execute_equation
from biomass_model.allometry.protocol import (
    classify_dap_domain,
    load_equation_registry,
    source_coverage_summary,
    validate_equation_registry,
)


def test_real_equation_registry_status_domain_and_veto():
    frame = load_equation_registry()
    summary = validate_equation_registry(frame)
    assert summary["rows"] == 230
    assert summary["catalog_rows"] == 222
    assert summary["by_tipo"]["SFB_painel"] == 222
    assert summary["requer_h"] == 127
    assert summary["requer_wd"] == 3
    sfb = frame[frame["tipo"] == "SFB_painel"]
    assert set(sfb["status"]) == {"catalogo"}
    assert set(sfb["unidade_agb"]) == {"conferir_na_fonte"}
    # catalogo nao executa
    with pytest.raises(KeyError, match="nao esta vetada"):
        execute_equation(
            __import__("pandas").DataFrame({"dap_cm": [20.0]}), equation="Eq.1",
        )
    # dominio de DAP da equacao executavel
    out = execute_equation(
        __import__("pandas").DataFrame({"dap_cm": [4.0, 10.0], "height_m": [20.0, 20.0],
                                        "wd_g_cm3": [0.6, 0.6]}),
        equation="AGB_Chave_2014", min_dap_cm=5.0,
    )
    assert out["agb_status"].tolist() == ["abaixo_dominio", "ok"]


def test_equation_registry_rejects_catalog_with_executable_unit():
    frame = load_equation_registry()
    bad = frame.copy()
    bad.loc[bad["tipo"] == "SFB_painel", "unidade_agb"] = "Mg/arvore"
    with pytest.raises(ValueError, match="unidade"):
        validate_equation_registry(bad)
    bad = frame.copy()
    bad.loc[bad["tipo"] == "SFB_painel", "status"] = "padrao"
    with pytest.raises(ValueError, match="status"):
        validate_equation_registry(bad)


def test_classify_dap_domain_boundaries():
    assert classify_dap_domain([4.9, 5.0, 50.0, 50.1, 0, float("nan")],
                               d_min_cm=5.0, d_max_cm=50.0) == [
        "abaixo_dominio", "dentro", "dentro", "acima_dominio",
        "dap_invalido", "dap_invalido",
    ]


def test_source_coverage_summary_has_h_wd_and_domain():
    frame = load_equation_registry()
    coverage = source_coverage_summary(frame)
    assert coverage["SFB_painel"]["n"] == 222
    assert 0.0 <= coverage["SFB_painel"]["frac_requer_h"] <= 1.0
    assert 0.0 <= coverage["SFB_painel"]["frac_requer_wd"] <= 1.0
    assert coverage["padrao_pantropical"]["n"] == 3
    assert coverage["padrao_pantropical"]["frac_requer_wd"] == pytest.approx(2 / 3)
