import numpy as np
import pandas as pd
import pytest

from biomass_model.validation.ceos import (
    ceos_metrics,
    criteria_table,
    screen_reference_plots,
    source_checklist,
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
    assert not bool(out.loc["not_independent", "project_criterion_independent"])
    assert out.loc["not_independent", "ceos_level"] == "full"
    assert out.loc["not_independent", "n_fail"] == 0
    assert out.loc["not_independent", "project_n_fail"] == 1
    assert out.loc["coarse", "ceos_level"] in {"conditional", "fail"}


def test_criteria_table_separates_ceos_from_project_and_no_80_90():
    table = criteria_table()
    by_name = {item["criterion"]: item for item in table["criteria"]}
    assert by_name["criterion_area"]["scope"] == "ceos"
    assert by_name["project_criterion_independent"]["scope"] == "projeto"
    assert by_name["g2_min_30_plots"]["scope"] == "projeto"
    assert by_name["g2_min_30_plots"]["origin"].startswith("critério do projeto")
    assert by_name["project_criterion_buffer"]["origin"].startswith("critério do projeto")
    assert table["nonexistent"][0]["status"] == "inexistente"
    assert "80-90%" in table["nonexistent"][0]["criterion"]


def test_screening_buffer_is_project_criterion():
    frame = pd.DataFrame([
        _plot(plot_id="near", distance_to_training_km=10.0),
        _plot(plot_id="far", distance_to_training_km=30.0),
    ])
    out = screen_reference_plots(frame, map_year=2020).set_index("plot_id")
    assert out.loc["near", "ceos_level"] == "full"
    assert bool(out.loc["far", "project_criterion_buffer"])
    assert not bool(out.loc["near", "project_criterion_buffer"])
    assert out.loc["near", "project_n_fail"] == 1


def test_ceos_check_cli_reports_criteria_origins_and_project_scope(tmp_path, capsys):
    import json

    import biomass_model.cli as cli

    csv = tmp_path / "plots.csv"
    pd.DataFrame([_plot(distance_to_training_km=10.0)]).to_csv(csv, index=False)
    code = cli.main([
        "ceos-check", "--reference", str(csv), "--map-year", "2020",
    ])
    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert "criteria_origins" in report
    scopes = {c["criterion"]: c["scope"] for c in report["criteria_origins"]["criteria"]}
    assert scopes["criterion_area"] == "ceos"
    assert scopes["project_criterion_buffer"] == "projeto"
    assert "project_criteria_pass" in report
    assert "g2_project_hint" in report
    assert "ceos_stage_hint" in report
    assert "[alias de compatibilidade" in report["ceos_stage_hint"]

    legacy_csv = tmp_path / "plots_legacy.csv"
    pd.DataFrame([_plot()]).to_csv(legacy_csv, index=False)
    assert cli.main([
        "ceos-check", "--reference", str(legacy_csv), "--map-year", "2020",
    ]) == 0
    legacy_report = json.loads(capsys.readouterr().out)
    assert "criterion_area" in legacy_report["criteria_pass"]
    assert "project_criterion_independent" in legacy_report["project_criteria_pass"]
    assert "project_criterion_buffer" not in legacy_report["project_criteria_pass"]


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


def test_source_checklist_classifies_presence_without_inventing():
    frame = pd.DataFrame({
        "source_id": ["S1", "S2"],
        "source": ["Fonte_ok", "Fonte_faltando"],
        "status": ["ingerido", "publicado; dados nao baixados"],
        "eligibility": ["apto", "requer_investigacao"],
        "recommended_role": ["validacao", "validacao"],
        "blockers": ["", "altura"],
        "parcel_support_ha": ["0.60 ha (100x60 m)", "nao informado"],
        "spatial_accuracy": ["centroide; location_accuracy_m=30 m", "sem coordenadas"],
        "height_available": ["sim", "nao"],
        "wood_density_available": ["sim (WD local)", "a verificar"],
        "year_range": ["2014", "a confirmar"],
        "provenance_license": ["CC BY", ""],
    })
    checklist = source_checklist(frame)
    assert checklist["protocol"] == "ceos_source_checklist_v1"
    assert checklist["n_sources"] == 2
    by_id = {item["source_id"]: item for item in checklist["sources"]}
    assert by_id["S1"]["checklist"]["area"]["status"] == "informado"
    assert by_id["S1"]["checklist"]["height"]["status"] == "disponivel"
    assert by_id["S1"]["checklist"]["license"]["status"] == "informado"
    assert by_id["S2"]["checklist"]["area"]["status"] == "nao_informado"
    assert by_id["S2"]["checklist"]["coords"]["status"] == "ausente"
    assert by_id["S2"]["checklist"]["wood_density"]["status"] == "verificar"
    assert by_id["S2"]["checklist"]["license"]["status"] == "ausente"
    assert by_id["S2"]["checklist"]["period"]["status"] == "verificar"
