import numpy as np
import pandas as pd
import pytest

from biomass_model.validation.ceos import (
    ceos_metrics,
    screen_reference_plots,
    uncertainty_budget,
)


def _plot(**overrides):
    row = {
        "plot_id": "P1", "agb_mg_ha": 100.0, "support_area_ha": 1.0,
        "allometric_equation": "AGB_Chave_2014",
        "biomass_definition": "aboveground woody",
        "reference_date": "2020-01-01", "location_accuracy_m": 10.0,
        "coord_decimals": 5, "independent": True,
    }
    row.update(overrides)
    return row


def test_screening_full_pass():
    out = screen_reference_plots(pd.DataFrame([_plot()]), map_year=2020)
    assert out.loc[0, "n_fail"] == 0
    assert out.loc[0, "ceos_level"] == "full"
    assert bool(out.loc[0, "criterion_coords"])


def test_screening_flags_coarse_coords_lag_and_independence():
    frame = pd.DataFrame([
        _plot(plot_id="coarse", location_accuracy_m=556.6, coord_decimals=2),
        _plot(plot_id="lag", reference_date="2010-01-01"),
        _plot(plot_id="not_independent", independent=False),
    ])
    out = screen_reference_plots(frame, map_year=2020).set_index("plot_id")
    assert not bool(out.loc["coarse", "criterion_coords"])
    assert not bool(out.loc["lag", "criterion_temporal"])
    assert not bool(out.loc["not_independent", "criterion_independent"])
    assert out.loc["coarse", "ceos_level"] in {"conditional", "fail"}


def test_screening_missing_allometry_is_critical():
    out = screen_reference_plots(
        pd.DataFrame([_plot(allometric_equation="")]), map_year=2020
    )
    assert not bool(out.loc[0, "criterion_allometry"])
    assert out.loc[0, "ceos_level"] == "fail"


def test_ceos_metrics_and_classes():
    observed = np.array([10.0, 60.0, 120.0, 250.0])
    predicted = np.array([12.0, 55.0, 130.0, 240.0])
    metrics = ceos_metrics(
        observed, predicted, lower=predicted - 20, upper=predicted + 20,
    )
    assert metrics["n"] == 4
    assert metrics["systematic_deviation"] == pytest.approx(-0.75)
    assert metrics["rmsd"] > 0
    assert metrics["interval_coverage"] > 0
    assert len(metrics["by_class"]) >= 3

    perfect = ceos_metrics(observed, observed)
    assert perfect["systematic_deviation"] == 0
    assert perfect["rmsd"] == 0
    assert perfect["r2"] == 1


def test_uncertainty_budget_sums_variances():
    budget = uncertainty_budget(
        map_sd=3, plot_measurement_sd=4, positional_sd=0,
        within_pixel_sampling_sd=0, harmonization_sd=0,
    )
    assert budget["total_sd"] == 5
