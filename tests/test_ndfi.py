import numpy as np

from biomass_model.ndfi import (
    S2_BANDS,
    S2_ENDMEMBERS,
    degradation_mask,
    ndfi_from_band_stack,
    ndfi_from_fractions,
    sma_fractions,
)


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


def test_ndfi_from_band_stack_and_missing():
    gv = {b: np.full((2, 2), S2_ENDMEMBERS[0][i]) for i, b in enumerate(S2_BANDS)}
    out = ndfi_from_band_stack(gv)
    assert out is not None and out.shape == (2, 2)
    assert np.nanmean(out) > 0.8
    soil = {b: np.full((2, 2), S2_ENDMEMBERS[2][i]) for i, b in enumerate(S2_BANDS)}
    assert np.nanmean(ndfi_from_band_stack(soil)) < 0.2
    assert ndfi_from_band_stack({"blue": np.zeros((2, 2))}) is None


def test_degradation_mask_only_forest():
    classes = np.array([3, 3, 4, 3, 3])
    ndfi = np.array([0.8, 0.3, 0.3, np.nan, 0.2])
    mask = degradation_mask(classes, ndfi, 0.5, forest_classes=(3,))
    # degrada apenas classe 3 com NDFI valido abaixo do limiar
    assert mask.tolist() == [False, True, False, False, True]
