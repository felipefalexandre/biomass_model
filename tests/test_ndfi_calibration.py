import numpy as np

from biomass_model.ndfi_calibration import best_threshold, threshold_metrics


def test_threshold_metrics_basic():
    ndfi = [0.8, 0.9, 0.2, 0.1]
    labels = [False, False, True, True]  # FN intacto, PAR degradado
    m = threshold_metrics(ndfi, labels, 0.5)
    assert (m["tp"], m["fp"], m["tn"], m["fn"]) == (2, 0, 2, 0)
    assert np.isclose(m["recall_degraded"], 1.0)
    assert np.isclose(m["specificity_intact"], 1.0)
    assert np.isclose(m["balanced_accuracy"], 1.0)


def test_best_threshold_separates():
    ndfi = [0.8, 0.85, 0.7, 0.25, 0.3, 0.2]
    labels = [False, False, False, True, True, True]
    best, results = best_threshold(ndfi, labels)
    assert 0.3 <= best["threshold"] <= 0.7
    assert np.isclose(best["balanced_accuracy"], 1.0)
    assert len(results) == 101
