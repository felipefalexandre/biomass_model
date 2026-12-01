import numpy as np

from biomass_model.ndfi import S2_ENDMEMBERS, ndfi_from_fractions, sma_fractions


def test_ndfi_pure_gv_is_high():
    refl = S2_ENDMEMBERS[0][:, None]  # pixel puro de vegetacao verde
    frac = sma_fractions(refl)
    ndfi = ndfi_from_fractions(frac)
    assert np.isfinite(ndfi).all()
    assert ndfi[0] > 0.8  # floresta integra -> NDFI alto


def test_ndfi_pure_soil_is_low():
    refl = S2_ENDMEMBERS[2][:, None]  # pixel puro de solo
    ndfi = ndfi_from_fractions(sma_fractions(refl))
    assert ndfi[0] < 0.2


def test_ndfi_range():
    rng = np.random.default_rng(0)
    refl = rng.uniform(0, 4000, size=(6, 50))
    ndfi = ndfi_from_fractions(sma_fractions(refl))
    finite = ndfi[np.isfinite(ndfi)]
    assert finite.size > 0
    assert np.all(finite >= -1.001) and np.all(finite <= 1.001)
