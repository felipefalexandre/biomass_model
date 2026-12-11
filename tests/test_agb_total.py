import numpy as np
import pandas as pd

from biomass_model.agb_total import harmonize_frame, total_agb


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
