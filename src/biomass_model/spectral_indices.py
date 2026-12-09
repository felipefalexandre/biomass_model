"""Indices espectrais derivaveis das bandas S2.

Formula unica usada em tres pontos para manter paridade (contrato treino<->mapa, docs/97):

- extracao de observacoes: ``observation_features._optical_features`` (via ``compute_indices``);
- export do feature store: ``FeatureStore.export`` (via ``add_spectral_indices``);
- inferencia do mapa: ``inference.map._add_evi`` (via ``add_spectral_indices``).

As bandas sao reflectancia de superficie (0-1) ou medias de janela. Todos os indices
retornam ``nan`` quando a divisao e invalida, para nao mascarar dado ausente como zero.

Nota: os indices que dependem de red-edge (NDRE, CIre, RENDVI, IRECI) NAO entram aqui
porque o composto anual ainda nao traz B5-B7/B8A (ver docs/113).
"""

from __future__ import annotations

from typing import Mapping

import numpy as np
import pandas as pd

#: Bandas S2 necessarias para o conjunto completo (nomes das bandas do composto).
S2_BAND_KEYS = ("blue", "green", "red", "nir", "swir16", "swir22")

#: Constante de solo do SAVI e alpha do NDPI (valores usuais da literatura).
SAVI_L = 0.5
NCPI_ALPHA = 0.74


def _div(num, den):
    """Divisao segura: ``nan`` onde o resultado nao for finito."""
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.true_divide(num, den)
    return np.where(np.isfinite(out), out, np.nan)


def compute_indices(bands: Mapping[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Calcula os indices espectrais a partir das bandas disponiveis.

    ``bands`` mapeia nome de banda (``blue``, ``green``, ``red``, ``nir``, ``swir16``,
    ``swir22``) para arrays de mesma forma. Retorna apenas os indices cujas bandas
    necessarias estao presentes.
    """
    b = {k: np.asarray(v, dtype="float64") for k, v in bands.items() if v is not None}
    out: dict[str, np.ndarray] = {}

    if all(k in b for k in ("nir", "red")):
        nir, red = b["nir"], b["red"]
        ndvi = _div(nir - red, nir + red)
        out["ndvi"] = ndvi
        out["kndvi"] = np.tanh(np.square(ndvi))
        out["savi"] = _div(nir - red, nir + red + SAVI_L) * (1.0 + SAVI_L)
        out["osavi"] = _div(nir - red, nir + red + 0.16)
        out["msavi2"] = _div(
            2.0 * nir + 1.0 - np.sqrt(np.maximum((2.0 * nir + 1.0) ** 2 - 8.0 * (nir - red), 0.0)),
            2.0,
        )

    if all(k in b for k in ("nir", "red", "blue")):
        nir, red, blue = b["nir"], b["red"], b["blue"]
        denom = nir + 6.0 * red - 7.5 * blue + 1.0
        out["evi"] = _div(2.5 * (nir - red), denom)

    if all(k in b for k in ("nir", "green")):
        out["gndvi"] = _div(b["nir"] - b["green"], b["nir"] + b["green"])

    if all(k in b for k in ("green", "red", "blue")):
        green, red, blue = b["green"], b["red"], b["blue"]
        out["vari"] = _div(green - red, green + red - blue)
        out["vig"] = _div(green - red, green + red)

    if all(k in b for k in ("red", "green", "nir")):
        out["psri"] = _div(b["red"] - b["green"], b["nir"])
    if all(k in b for k in ("red", "green")):
        out["pssr"] = _div(b["red"], b["green"])

    if all(k in b for k in ("nir", "red", "swir16")):
        mix = NCPI_ALPHA * b["red"] + (1.0 - NCPI_ALPHA) * b["swir16"]
        out["ndpi"] = _div(b["nir"] - mix, b["nir"] + mix)

    if all(k in b for k in ("nir", "swir16")):
        out["afri1600"] = _div(b["nir"] - 0.5 * b["swir16"], b["nir"] + 0.5 * b["swir16"])
    if all(k in b for k in ("nir", "swir22")):
        out["afri2100"] = _div(b["nir"] - 0.5 * b["swir22"], b["nir"] + 0.5 * b["swir22"])

    return out


def add_spectral_indices(
    frame: pd.DataFrame,
    *,
    prefix: str = "s2",
    overwrite: bool = False,
) -> pd.DataFrame:
    """Acrescenta os indices derivaveis a um DataFrame com colunas ``{prefix}_{banda}``.

    Idempotente: por padrao nao sobrescreve colunas ja existentes (``overwrite=False``),
    o que permite rodar no export e na inferencia sem alterar valores ja extraidos.
    """
    bands = {
        key: pd.to_numeric(frame[f"{prefix}_{key}"], errors="coerce").to_numpy(dtype="float64")
        for key in S2_BAND_KEYS
        if f"{prefix}_{key}" in frame.columns
    }
    if not bands:
        return frame
    for name, values in compute_indices(bands).items():
        col = f"{prefix}_{name}"
        if col in frame.columns and not overwrite:
            continue
        frame[col] = values.astype("float32")
    return frame
