import numpy as np
import pandas as pd
import pytest

from biomass_model.agb_total import (
    filter_target_definition,
    harmonize_frame,
    plausibility_qa,
    total_agb,
)


def test_total_agb_by_class():
    assert total_agb(100.0, 3) == 102.0
    assert total_agb(20.0, 15) == 28.0
    assert total_agb(10.0, 39) == 18.0
    assert np.isnan(total_agb(10.0, 33))
    assert np.isnan(total_agb(np.nan, 3))


def test_harmonize_frame_adds_range_and_quality():
    frame = pd.DataFrame({
        "mapbiomas_class": [3, 15, 33],
        "agb_mg_ha": [100.0, 20.0, 50.0],
        "agb_uncertainty_mg_ha": [10.0, 2.0, 1.0],
    })
    out = harmonize_frame(frame)
    assert out.loc[0, "agb_total_mg_ha"] == 102.0
    assert out.loc[1, "agb_total_mg_ha"] == 28.0
    assert np.isnan(out.loc[2, "agb_total_mg_ha"])
    assert out.loc[0, "agb_total_quality"] == "estimated_nonwoody"
    assert out.loc[2, "agb_total_quality"] == "unknown_class"
    assert out.loc[0, "agb_total_method"].startswith("woody_ifn")
    # incerteza: sqrt(10^2 + 1.5^2) na floresta (faixa 1-4)
    assert abs(out.loc[0, "agb_total_uncertainty_mg_ha"] - np.sqrt(100 + 1.5 ** 2)) < 1e-9
    assert out.loc[0, "agb_woody_mg_ha"] == 100.0


def test_plausibility_qa_flags_outliers_with_reasons():
    df = pd.DataFrame({
        "observation_id": ["a", "b", "c", "d", "e"],
        "agb_mg_ha": [1944.75, 0.05, 0.0, np.nan, 50.0],
    })
    out, report = plausibility_qa(df, value_col="agb_mg_ha")
    assert out["plausibility_flag"].tolist() == [True, True, True, True, False]
    reasons = out.set_index("observation_id")["plausibility_reason"]
    assert "acima_limite_plausivel" in reasons["a"]
    assert "abaixo_minimo_suspeito" in reasons["b"]
    assert reasons["c"] == "nao_positivo"
    assert reasons["d"] == "nao_finito"
    assert report["n_flagged"] == 4
    assert report["by_reason"]["acima_limite_plausivel(>500)"] == 1
    assert any(item["id"] == "a" and item["value_mg_ha"] == 1944.75
               for item in report["outliers"])
    assert report["outliers"][0]["reason"]


def test_filter_target_definition_excludes_woody_fallback_by_default():
    frame = pd.DataFrame({
        "observation_id": ["a", "b", "c"],
        "agb_target_definition": ["total_v1", "woody_fallback", "total_v1"],
    })
    filtered, dropped, n_fallback = filter_target_definition(frame)
    assert list(filtered["observation_id"]) == ["a", "c"]
    assert dropped == 1
    assert n_fallback == 1

    kept, dropped_opt, n_opt = filter_target_definition(
        frame, allow_woody_fallback=True,
    )
    assert len(kept) == 3
    assert dropped_opt == 0
    assert n_opt == 1

    legacy = frame.drop(columns=["agb_target_definition"])
    same, dropped_legacy, n_legacy = filter_target_definition(legacy)
    assert len(same) == 3 and dropped_legacy == 0 and n_legacy == 0
