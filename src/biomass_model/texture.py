"""Textura de janelas raster via GLCM (sem dependencia de scikit-image).

O GLCM e calculado em uma janela local (por exemplo, 1 km), quantizado em 16
niveis, em quatro direcoes. As metricas sao medias das direcoes:

- contraste, homogeneidade, energia (ASM), entropia e correlacao.

Textura de dossel e um bloco documentado no catalogo (docs/62); aqui ela e
calculada apenas para bandas continuas (NIR/SWIR no S2, VH no S1).
"""

from __future__ import annotations

import numpy as np

OFFSETS = ((0, 1), (-1, 1), (1, 0), (1, 1))
KEYS = ("contrast", "homogeneity", "asm", "entropy", "correlation")


def _empty() -> dict[str, float]:
    return {key: float("nan") for key in KEYS}


def glcm_features(array: np.ndarray, levels: int = 16) -> dict[str, float]:
    """Metricas GLCM medias em quatro direcoes para uma janela 2D."""
    arr = np.asarray(array, dtype="float64")
    valid = np.isfinite(arr)
    if valid.sum() < 9:
        return _empty()
    lo, hi = np.nanpercentile(arr[valid], [2, 98])
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        return _empty()

    quant = np.full(arr.shape, -1, dtype="int16")
    scaled = (arr[valid] - lo) / (hi - lo) * (levels - 1)
    quant[valid] = np.clip(np.rint(scaled), 0, levels - 1).astype("int16")

    height, width = quant.shape
    i_idx, j_idx = np.indices((levels, levels))
    metrics = {key: [] for key in KEYS}
    for di, dj in OFFSETS:
        y1 = slice(max(0, di), height + min(0, di))
        x1 = slice(max(0, dj), width + min(0, dj))
        y2 = slice(max(0, -di), height + min(0, -di))
        x2 = slice(max(0, -dj), width + min(0, -dj))
        a, b = quant[y1, x1], quant[y2, x2]
        mask = (a >= 0) & (b >= 0)
        if mask.sum() < 4:
            continue
        matrix = np.zeros((levels, levels), dtype="float64")
        np.add.at(matrix, (a[mask], b[mask]), 1.0)
        matrix /= matrix.sum()
        diff2 = (i_idx - j_idx) ** 2
        metrics["contrast"].append(float((diff2 * matrix).sum()))
        metrics["homogeneity"].append(float((matrix / (1.0 + diff2)).sum()))
        metrics["asm"].append(float((matrix ** 2).sum()))
        nonzero = matrix[matrix > 0]
        metrics["entropy"].append(float(-(nonzero * np.log(nonzero)).sum()))

        mu_i = (i_idx * matrix).sum()
        mu_j = (j_idx * matrix).sum()
        sd_i = np.sqrt(((i_idx - mu_i) ** 2 * matrix).sum())
        sd_j = np.sqrt(((j_idx - mu_j) ** 2 * matrix).sum())
        denom = sd_i * sd_j
        if denom > 0:
            corr = ((i_idx - mu_i) * (j_idx - mu_j) * matrix).sum() / denom
            metrics["correlation"].append(float(corr))

    return {
        key: float(np.mean(values)) if values else float("nan")
        for key, values in metrics.items()
    }


def texture_features(array: np.ndarray, *, prefix: str,
                     levels: int = 16) -> dict[str, float]:
    """Metricas de textura com prefixo de origem (ex.: s2, s1)."""
    return {f"{prefix}_tex_{key}": value
            for key, value in glcm_features(array, levels=levels).items()}
