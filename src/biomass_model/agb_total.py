"""Harmonização de AGB lenhosa (IFN) para AGB total acima do solo.

O alvo do produto passou a ser **AGB total** (lenhosa + não lenhosa). As equações
do IFN medem, em regra, biomassa lenhosa de árvores; pastagem, campo e agricultura
têm um componente herbáceo/arbustivo que não é medido por essas equações.

Esta é uma harmonização de **primeira ordem**, explícita e configurável:
    AGB_total = AGB_lenhosa + componente_não_lenhosa(classe)

Os valores centrais e as faixas são defaults da literatura, não calibração local.
Cada linha recebe método, qualidade e fonte; a incerteza do componente não lenhoso
é combinada em quadratura com a incerteza lenhosa quando disponível.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .vegetation_mask import class_group

#: (low, central, high) em Mg/ha de AGB não lenhosa por grupo fino.
#: Fontes: Castro & Kauffman (1998) e revisão de serrapilheira/estrato rasteiro do
#: Cerrado (2,5-10,4 Mg/ha); pastagem ~4 MgC/ha ~= 8 Mg/ha (Santos et al. 2022);
#: soja ~7,5 e milho ~17,6 Mg/ha (biomassa acima do solo, HI~0,4); floresta: componente
#: herbáceo pequeno, tratado como 1-4 Mg/ha.
NONWOODY_DEFAULTS: dict[str, tuple[float, float, float]] = {
    "forest": (1.0, 2.0, 4.0),
    "mangrove": (1.0, 3.0, 5.0),
    "savanna": (2.5, 6.0, 10.4),
    "grassland": (2.5, 6.0, 10.4),
    "wetland": (3.0, 8.0, 15.0),
    "pasture": (3.0, 8.0, 15.0),
    "agriculture": (3.0, 8.0, 20.0),
    "mosaic": (3.0, 8.0, 15.0),
}

NONWOODY_SOURCE = {
    "forest": "componente herbáceo/arbustivo pequeno; default de primeira ordem",
    "mangrove": "default de primeira ordem; não calibrado",
    "savanna": "Castro & Kauffman 1998; estrato rasteiro 2,5-10,4 Mg/ha",
    "grassland": "Castro & Kauffman 1998; estrato rasteiro 2,5-10,4 Mg/ha",
    "wetland": "default de primeira ordem; não calibrado",
    "pasture": "Santos et al. 2022 (~4 MgC/ha); faixa de pastagem tropical",
    "agriculture": "soja ~7,5 e milho ~17,6 Mg/ha; faixa de lavouras",
    "mosaic": "mosaico agropecuário; default de primeira ordem",
}

METHOD = "woody_ifn_plus_nonwoody_default_v1"


def total_agb(
    woody_mg_ha: float,
    class_code: object,
    *,
    scenario: str = "central",
) -> float:
    """AGB total para uma observação (Mg/ha)."""
    if not np.isfinite(woody_mg_ha):
        return float("nan")
    group = class_group(class_code)
    defaults = NONWOODY_DEFAULTS.get(group)
    if defaults is None:
        return float("nan")
    low, central, high = defaults
    extra = {"low": low, "central": central, "high": high}[scenario]
    return float(woody_mg_ha + extra)


def harmonize_frame(
    frame: pd.DataFrame,
    *,
    class_col: str = "mapbiomas_class",
    woody_col: str = "agb_mg_ha",
    uncertainty_col: str = "agb_uncertainty_mg_ha",
    target_col: str = "agb_total_mg_ha",
) -> pd.DataFrame:
    """Adiciona AGB total, faixa, componente não lenhoso, método e qualidade.

    Preserva a AGB lenhosa em ``agb_woody_mg_ha``. Linhas sem classe conhecida
    recebem ``NaN`` no alvo total e ``agb_total_quality='unknown_class'``.
    """
    if class_col not in frame.columns:
        raise KeyError(f"coluna de classe ausente: {class_col}")
    if woody_col not in frame.columns:
        raise KeyError(f"coluna de AGB lenhosa ausente: {woody_col}")

    out = frame.copy()
    woody = pd.to_numeric(out[woody_col], errors="coerce")
    out["agb_woody_mg_ha"] = woody

    groups = out[class_col].map(class_group)
    defaults = groups.map(NONWOODY_DEFAULTS)
    has_default = defaults.notna()
    low = defaults.map(lambda v: v[0] if isinstance(v, tuple) else np.nan)
    central = defaults.map(lambda v: v[1] if isinstance(v, tuple) else np.nan)
    high = defaults.map(lambda v: v[2] if isinstance(v, tuple) else np.nan)

    out["agb_nonwoody_mg_ha"] = central.astype(float)
    out[target_col] = np.where(has_default, woody + central, np.nan)
    out[f"{target_col}_low"] = np.where(has_default, woody + low, np.nan)
    out[f"{target_col}_high"] = np.where(has_default, woody + high, np.nan)
    out["agb_total_method"] = np.where(has_default, METHOD, "")
    out["agb_total_quality"] = np.where(
        ~has_default, "unknown_class",
        np.where(central > 0, "estimated_nonwoody", "measured_woody"),
    )
    out["agb_total_source"] = groups.map(NONWOODY_SOURCE).fillna("")

    if uncertainty_col in out.columns:
        base = pd.to_numeric(out[uncertainty_col], errors="coerce")
        half_range = (high - low) / 2.0
        out["agb_total_uncertainty_mg_ha"] = np.sqrt(base ** 2 + half_range ** 2)
    else:
        out["agb_total_uncertainty_mg_ha"] = (high - low) / 2.0
    return out
