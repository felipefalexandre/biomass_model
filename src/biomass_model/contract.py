"""Contrato de features entre treino e inferência (tabular e mapa).

Registra, por feature, fonte, unidade, grupo, politica de ausentes; e, no bundle, suporte,
janela temporal, classes de dominio, AOA e clipping. Valida ausencias antes da previsao e
separa NoData de fora do dominio e de extrapolacao.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CONTRACT_VERSION = 1

PREFIX_SOURCE = {
    "s2_": "Sentinel-2 L2A",
    "s1_": "Sentinel-1 RTC",
    "ls_": "Landsat C2 L2",
    "era5_": "ERA5-Land",
    "mb_": "MapBiomas Colecao 11",
    "clim_": "MERGE/CPTEC",
}
TERRAIN = {"elev", "slope", "aspect"}
CAT_PREFIX = "cat_"


def _group(name: str) -> str:
    if name in TERRAIN:
        return "terrain"
    if name.startswith(CAT_PREFIX):
        return "categorical"
    for prefix in PREFIX_SOURCE:
        if name.startswith(prefix):
            return prefix.rstrip("_")
    return "other"


def _source(name: str) -> str:
    if name in TERRAIN:
        return "Copernicus DEM GLO-30"
    if name.startswith(CAT_PREFIX):
        return "derivada da categoria"
    for prefix, source in PREFIX_SOURCE.items():
        if name.startswith(prefix):
            return source
    return "desconhecida"


def _unit(name: str) -> str:
    if name.startswith("clim_precip") or name.startswith("clim_dry"):
        return "mm" if "months" not in name else "contagem"
    if name == "elev":
        return "m"
    if name in {"slope", "aspect"}:
        return "graus"
    if name.startswith("mb_"):
        return "contagem/anos"
    if name.startswith(("s2_", "s1_", "ls_")):
        return "reflectancia/indice"
    if name.startswith("era5_"):
        return "variavel climatica"
    return "desconhecida"


def build_contract(
    features,
    *,
    categorical_levels: dict | None = None,
    aoa: dict | None = None,
    domain_classes=(3, 4),
    prediction_clip=(0.0, 600.0),
    support: str = "not_recorded",
    temporal_window: str = "observation_year",
) -> dict:
    return {
        "version": CONTRACT_VERSION,
        "target_unit": "Mg/ha",
        "support": support,
        "temporal_window": temporal_window,
        "missing_policy": "error_for_missing_columns; nodata_flag_for_nonfinite_rows",
        "prediction_clip": [float(prediction_clip[0]), float(prediction_clip[1])],
        "domain_classes": list(domain_classes) if domain_classes else None,
        "categorical_levels": categorical_levels or {},
        "features": [
            {
                "name": f, "group": _group(f), "source": _source(f), "unit": _unit(f),
                "missing_policy": "error",
            }
            for f in features
        ],
        "aoa": {
            "threshold": aoa.get("threshold"),
            "quantile": aoa.get("quantile"),
            "n_reference": aoa.get("n_reference"),
        } if aoa else None,
    }


def check_features(
    frame: pd.DataFrame,
    features,
    *,
    context: str = "inferencia",
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Valida colunas e finitude. Retorna X, mascara de linhas finitas e relatorio."""
    features = list(features)
    missing = [f for f in features if f not in frame.columns]
    if missing:
        raise KeyError(f"{context}: features ausentes no contrato: {missing}")
    X = frame[features].to_numpy(dtype="float64")
    finite = np.isfinite(X).all(axis=1)
    nonfinite_features = [f for i, f in enumerate(features) if (~np.isfinite(X[:, i])).any()]
    report = {
        "context": context,
        "n_rows": int(len(frame)),
        "n_features": len(features),
        "missing": missing,
        "n_rows_nonfinite": int((~finite).sum()),
        "nonfinite_features": nonfinite_features,
    }
    return X, finite, report
