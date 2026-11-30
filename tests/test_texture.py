import numpy as np

from biomass_model.texture import glcm_features, texture_features


def test_glcm_checkerboard_has_high_contrast():
    board = (np.indices((32, 32)).sum(axis=0) % 2).astype("float64")
    metrics = glcm_features(board, levels=4)
    assert metrics["contrast"] > 0
    assert metrics["entropy"] > 0
    assert 0 <= metrics["homogeneity"] <= 1
    assert 0 <= metrics["asm"] <= 1


def test_glcm_constant_window_is_degenerate():
    metrics = glcm_features(np.full((16, 16), 5.0), levels=8)
    assert np.isnan(metrics["contrast"])
    assert np.isnan(metrics["entropy"])


def test_texture_features_prefix():
    board = (np.indices((24, 24)).sum(axis=0) % 2).astype("float64")
    features = texture_features(board, prefix="s2")
    assert set(features) == {
        "s2_tex_contrast", "s2_tex_homogeneity", "s2_tex_asm",
        "s2_tex_entropy", "s2_tex_correlation",
    }
    assert np.isfinite(features["s2_tex_contrast"])
