import numpy as np
import pytest

from biomass_model.degradation import (
    STATE_DEFORESTED_NEXT,
    STATE_DEGRADED,
    STATE_INTACT,
    STATE_OUTSIDE,
    STATE_RECOVERING,
    degradation_severity,
    estimate_degraded_agb,
    ndfi_reference,
    retention_ratio,
    temporal_state,
)


def test_ndfi_reference_uses_intact_forest():
    nd = np.array([0.9, 0.8, 0.4, 0.86])
    cls = np.array([3, 3, 3, 4])
    ref = ndfi_reference(nd, cls, threshold=0.55)
    assert ref == pytest.approx(0.85)


def test_severity_zero_at_reference_and_one_at_floor():
    sev = degradation_severity(np.array([0.8, 0.4, 0.0, -0.2]), ndfi_ref=0.8, ndfi_floor=0.0)
    assert sev[0] == 0.0
    assert sev[1] == 0.5
    assert sev[2] == 1.0
    assert sev[3] == 1.0


def test_temporal_state_transitions():
    prev = np.array([3, 3, 4, 3, 3, np.nan])
    curr = np.array([3, 3, 3, 3, 2, 3])
    nxt = np.array([3, 3, 3, 1, 3, np.nan])
    state = temporal_state(prev, curr, nxt)
    assert state[0] == STATE_INTACT
    assert state[1] == STATE_INTACT
    assert state[2] == STATE_RECOVERING
    assert state[3] == STATE_DEFORESTED_NEXT
    assert state[4] == STATE_OUTSIDE


def test_retention_intact_is_one_and_severe_is_floor():
    sev = np.array([0.0, 1.0])
    state = np.array([STATE_INTACT, STATE_DEGRADED])
    ret = retention_ratio(sev, state)
    assert ret[0] == 1.0
    assert ret[1] == 0.10


def test_estimate_averages_and_exclusions():
    pot = np.array([200.0, 200.0, 200.0, 200.0])
    ndfi = np.array([0.8, 0.4, 0.8, 0.8])
    prev = np.array([3, 3, 3, 3])
    curr = np.array([3, 3, 4, 3])
    nxt = np.array([3, 3, 3, 1])
    final, ret, state = estimate_degraded_agb(
        pot, ndfi, prev, curr, nxt, ndfi_ref=0.8, forest_classes=(3,),
    )
    assert final[0] == 200.0          # intacto
    assert final[1] == pytest.approx(110.0)  # degradado: 200 * (1 - 0.9*0.5)
    assert final[2] == 200.0          # savana (classe 4) sem desconto NDFI
    assert np.isnan(final[3])         # desmatado no ano seguinte
    assert state[3] == STATE_DEFORESTED_NEXT


def test_estimate_skips_nan_potential():
    pot = np.array([np.nan])
    final, _, _ = estimate_degraded_agb(
        pot, np.array([0.4]), np.array([3]), np.array([3]), np.array([3]),
        ndfi_ref=0.8,
    )
    assert np.isnan(final[0])
