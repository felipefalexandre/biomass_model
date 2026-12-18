import numpy as np

from biomass_model.g3_g4_diagnostics import (
    aoa_rows,
    ic_by_agb_bin,
    unsupported_class_rows,
)


def test_aoa_rows_flags_outside_and_reason():
    rows = aoa_rows(
        distances=[5.0, 6.0, 2.0],
        inside=[False, False, True],
        errors=[20.0, 30.0, 5.0],
        groups=["Amazônia", "Amazônia", "Cerrado"],
    )
    by_group = {r["group"]: r for r in rows}
    amaz = by_group["Amazônia"]
    assert amaz["n"] == 2
    assert amaz["coverage_fraction"] == 0.0
    assert amaz["n_outside"] == 2
    assert amaz["flag"] == "aoa_extrapolacao"
    assert "cobertura AOA" in amaz["reason"]
    assert amaz["error_outside_mean_abs"] == 25.0
    cerrado = by_group["Cerrado"]
    assert cerrado["coverage_fraction"] == 1.0
    assert cerrado["flag"] == "ok"
    assert cerrado["reason"] is None


def test_unsupported_classes_rows_with_flag_and_reason():
    entries = [
        {"code": 5, "label": "Mangue", "area_ha": 12.5, "status": "sem_calculo"},
        {"code": 49, "label": "Restinga Arborizada", "area_ha": 0.0,
         "status": "sem_calculo"},
        {"code": 3, "label": "Formação Florestal", "area_ha": 5.0,
         "status": "sem_calculo"},
    ]
    rows = unsupported_class_rows(
        entries, template="t1", observed_training_classes={3},
    )
    by_code = {r["code"]: r for r in rows}
    assert by_code[5]["flag"] == "sem_calculo_sem_suporte"
    assert by_code[5]["observed_in_training"] is False
    assert "classe 5" in by_code[5]["reason"]
    assert "sem observacao no treino" in by_code[5]["reason"]
    assert by_code[49]["flag"] == "sem_area_no_template"
    assert by_code[49]["area_ha"] == 0.0
    assert "sem area" in by_code[49]["reason"]
    assert by_code[3]["observed_in_training"] is True
    assert by_code[3]["flag"] == "sem_calculo_sem_suporte"


def test_ic_by_agb_bin_flags_low_coverage_without_correction():
    target = [10.0] * 10 + [200.0, 210.0]
    lo = [0.0] * 9 + [0.0, 100.0, 100.0]
    hi = [30.0] * 9 + [-5.0, 150.0, 150.0]
    rows = ic_by_agb_bin(
        target=target, lo=lo, hi=hi, method="cv_plus",
    )
    by_range = {r["agb_range_mg_ha"]: r for r in rows}
    low = by_range["<20"]
    assert low["n"] == 10
    assert low["coverage"] == 0.9
    assert low["flag"] == "ok"
    high = by_range[">=150"]
    assert high["n"] == 2
    assert high["coverage"] == 0.0
    assert high["flag"] == "cobertura_fora_85_95"
    assert "fora de" in high["reason"]
    assert high["width_mean"] == 50.0
