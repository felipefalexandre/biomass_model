"""NDFI (Normalized Difference Fraction Index) a partir de Spectral Mixture Analysis.

Referências:
- Souza Jr. et al. (2005), Remote Sensing of Environment 98:329-343
  ("Combining spectral and spatial information to map canopy damage from selective
  logging and forest fires"), índice original, 94% de acurácia.
- Implementação de endmembers/SMA do MapBiomas (``mapbiomas-brazil/amazon/SMA_NDFI.py``).
- Souza Jr. et al. (2013, 2019) e openMRV/CODED usam NDFI para degradação florestal.

Formula (frações GV, NPV, Soil, Shade):
    GVshade = GV / (GV + NPV + Soil)
    NDFI = (GVshade - (NPV + Soil)) / (GVshade + NPV + Soil)
NDFI ∈ [-1, 1]: floresta íntegra tende a +1 (GV alto, NPV/solo baixos); degradação
(extração seletiva, fogo, borda) reduz o NDFI; solo exposto/desmatamento fica baixo/negativo.
"""

from __future__ import annotations

import numpy as np

#: Endmembers [blue, green, red, nir, swir1, swir2] em reflectância 0-10000 (MapBiomas).
S2_ENDMEMBERS = np.array([
    [119.0, 475.0, 169.0, 6250.0, 2399.0, 675.0],       # GV (vegetação verde)
    [1514.0, 1597.0, 1421.0, 3053.0, 7707.0, 1975.0],   # NPV (vegetação não fotossintética)
    [1799.0, 2479.0, 3158.0, 5437.0, 7707.0, 6646.0],   # solo
    [4031.0, 8714.0, 7900.0, 8989.0, 7002.0, 6607.0],   # nuvem
], dtype="float64")

#: Classes SCL consideradas inválidas (0 nodata, 1 saturado, 3 sombra, 8/9/10 nuvem, 11 neve).
DEFAULT_SCL_INVALID = (0, 1, 3, 8, 9, 10, 11)

S2_BANDS = ("blue", "green", "red", "nir", "swir16", "swir22")


def sma_fractions(reflectance: np.ndarray, endmembers: np.ndarray = S2_ENDMEMBERS) -> np.ndarray:
    """Frações por mínimos quadrados. ``reflectance`` (B, N) -> frações (K, N), >= 0."""
    refl = np.asarray(reflectance, dtype="float64")
    frac, *_ = np.linalg.lstsq(endmembers.T, refl, rcond=None)
    return np.clip(frac, 0.0, None)


def ndfi_from_fractions(fractions: np.ndarray) -> np.ndarray:
    gv, npv, soil = fractions[0], fractions[1], fractions[2]
    denom = gv + npv + soil
    with np.errstate(divide="ignore", invalid="ignore"):
        gvshade = np.where(denom > 0, gv / denom, np.nan)
        npvsoil = npv + soil
        return (gvshade - npvsoil) / (gvshade + npvsoil)


def ndfi_from_s2(path: str, *, scl_invalid=DEFAULT_SCL_INVALID) -> np.ndarray:
    """NDFI por pixel (1D, NaN fora de pixels válidos) a partir de um recorte S2."""
    import rasterio

    with rasterio.open(path) as ds:
        desc = [str(d).lower() for d in (ds.descriptions or ())]
        missing = [b for b in S2_BANDS if b not in desc]
        if missing:
            raise ValueError(f"S2 sem bandas {missing}: {path}")
        bands = [desc.index(b) + 1 for b in S2_BANDS]
        refl = ds.read(bands).reshape(len(bands), -1).astype("float64")
        if "scl" in desc:
            scl = ds.read(desc.index("scl") + 1).reshape(-1)
        else:
            scl = np.zeros(refl.shape[1])
    valid = np.isfinite(refl).all(axis=0) & ~np.isin(scl, list(scl_invalid))
    out = np.full(refl.shape[1], np.nan, dtype="float64")
    if valid.any():
        out[valid] = ndfi_from_fractions(sma_fractions(refl[:, valid]))
    return out


def mean_ndfi(path: str, *, scl_invalid=DEFAULT_SCL_INVALID) -> float:
    values = ndfi_from_s2(path, scl_invalid=scl_invalid)
    finite = values[np.isfinite(values)]
    return float(np.mean(finite)) if finite.size else float("nan")
