import numpy as np
import pandas as pd
import pytest

from biomass_model.spectral_indices import add_spectral_indices, compute_indices

BANDS = {
    "nir": 0.5,
    "red": 0.1,
    "green": 0.2,
    "blue": 0.05,
    "swir16": 0.2,
    "swir22": 0.15,
}


def _one(bands):
    return {k: np.array([v]) for k, v in bands.items()}


def test_compute_indices_core_values():
    out = compute_indices(_one(BANDS))
    assert out["ndvi"][0] == pytest.approx((0.5 - 0.1) / (0.5 + 0.1))
    assert out["savi"][0] == pytest.approx((0.5 - 0.1) / (0.5 + 0.1 + 0.5) * 1.5)
    assert out["osavi"][0] == pytest.approx((0.5 - 0.1) / (0.5 + 0.1 + 0.16))
    assert out["gndvi"][0] == pytest.approx((0.5 - 0.2) / (0.5 + 0.2))
    assert out["vari"][0] == pytest.approx((0.2 - 0.1) / (0.2 + 0.1 - 0.05))
    assert out["vig"][0] == pytest.approx((0.2 - 0.1) / (0.2 + 0.1))
    assert out["psri"][0] == pytest.approx((0.1 - 0.2) / 0.5)
    assert out["pssr"][0] == pytest.approx(0.1 / 0.2)
    assert out["kndvi"][0] == pytest.approx(np.tanh(((0.5 - 0.1) / (0.5 + 0.1)) ** 2))


def test_compute_indices_ndpi_and_afri():
    out = compute_indices(_one(BANDS))
    mix = 0.74 * 0.1 + 0.26 * 0.2
    assert out["ndpi"][0] == pytest.approx((0.5 - mix) / (0.5 + mix))
    assert out["afri1600"][0] == pytest.approx((0.5 - 0.5 * 0.2) / (0.5 + 0.5 * 0.2))
    assert out["afri2100"][0] == pytest.approx((0.5 - 0.5 * 0.15) / (0.5 + 0.5 * 0.15))
    assert out["evi"][0] == pytest.approx(
        2.5 * (0.5 - 0.1) / (0.5 + 6 * 0.1 - 7.5 * 0.05 + 1)
    )


def test_compute_indices_only_for_available_bands():
    out = compute_indices(_one({"nir": 0.5, "red": 0.1}))
    assert "ndvi" in out and "evi" not in out
    assert "afri1600" not in out
    out = compute_indices(_one({"red": 0.1}))
    assert out == {}


def test_add_spectral_indices_idempotent():
    frame = pd.DataFrame({f"s2_{k}": [v] for k, v in BANDS.items()})
    frame["s2_ndvi"] = [-9.0]  # valor sentinela: nao deve ser sobrescrito
    out = add_spectral_indices(frame)
    assert out.loc[0, "s2_ndvi"] == -9.0
    for name in ("savi", "osavi", "msavi2", "gndvi", "vari", "vig", "psri",
                 "pssr", "ndpi", "kndvi", "afri1600", "afri2100", "evi"):
        assert f"s2_{name}" in out.columns
    out2 = add_spectral_indices(out)
    assert out2.loc[0, "s2_savi"] == pytest.approx(out.loc[0, "s2_savi"])


def test_add_spectral_indices_without_bands_is_noop():
    frame = pd.DataFrame({"other": [1.0]})
    out = add_spectral_indices(frame)
    assert list(out.columns) == ["other"]
