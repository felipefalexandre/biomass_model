"""Estimativa experimental de AGB em vegetacao degradada (ADR-0036).

Nao ha inventario de campo em areas degradadas (ADR-0035). A estrategia e estimar a biomassa
a partir de:

1. **potencial de floresta intacta** — predicao do modelo campo-first (calibrado em floresta
   cheia);
2. **severidade de degradacao** — NDFI como proxy de condicao de dossel (Souza Jr. et al. 2005),
   normalizado pela distribucao de referencia de floresta intacta;
3. **estado temporal** — trajetoria de classes do MapBiomas (t-1, t, t+1) e anos desde a mudanca,
   para distinguir floresta estavel, degradada, em recuperacao e desmatada no ano seguinte.

    AGB_degradada = AGB_potencial * retencao(severidade, estado)

A retencao e monotona e limitada a [r_min, 1]. **Nao e validada por campo**; e uma estimativa
experimental, com flag explicita e sensibilidade aos parametros. GEDI/EBA servem como benchmark,
nunca como calibracao de producao (ADR-0027).
"""

from __future__ import annotations

from typing import Any

import numpy as np

#: Codigos de estado temporal por pixel.
STATE_OUTSIDE = 0        # fora do dominio 3/4 ou sem dado
STATE_INTACT = 1         # 3/4 em t-1, t, t+1 e NDFI >= referencia
STATE_DEGRADED = 2       # 3/4 em t-1, t, t+1 e NDFI < referencia
STATE_RECOVERING = 3     # transicao 4->3 (savana->floresta) no ano
STATE_DEFORESTED_NEXT = 4  # classe em t+1 fora de 3/4 (desmatamento no ano seguinte)
STATE_UNKNOWN_NEXT = 5   # t+1 indisponivel; tratado como estavel

STATE_NAMES = {
    STATE_OUTSIDE: "outside",
    STATE_INTACT: "intact",
    STATE_DEGRADED: "degraded",
    STATE_RECOVERING: "recovering",
    STATE_DEFORESTED_NEXT: "deforested_next",
    STATE_UNKNOWN_NEXT: "unknown_next",
}

#: Parametros default da retencao (documentados como premissa; ver ADR-0036).
RETENTION_DEFAULTS: dict[str, float] = {
    "r_min": 0.10,          # retencao minima (NDFI <= piso)
    "alpha": 1.0,           # curvatura severidade -> retencao
    "recovering_bonus": 0.10,   # bonus para regeneracao 4->3
    "recent_penalty": 0.05,     # penalidade para mudanca muito recente
    "recent_years": 1.0,        # "recente" = anos desde mudanca <= este valor
}


def ndfi_reference(ndfi: np.ndarray, forest_class: np.ndarray,
                   threshold: float) -> float:
    """Mediana de NDFI da floresta intacta (classe florestal e NDFI >= limiar)."""
    nd = np.asarray(ndfi, dtype="float64")
    cls = np.asarray(forest_class, dtype="float64")
    sel = np.isfinite(nd) & np.isin(cls, [3]) & (nd >= threshold)
    if not sel.any():
        sel = np.isfinite(nd) & np.isin(cls, [3, 4]) & (nd >= threshold)
    if not sel.any():
        return float("nan")
    return float(np.nanmedian(nd[sel]))


def degradation_severity(ndfi: np.ndarray, ndfi_ref: float,
                         ndfi_floor: float = 0.0) -> np.ndarray:
    """Severidade em [0, 1]: 0 na referencia intacta, 1 no piso (solo exposto)."""
    nd = np.asarray(ndfi, dtype="float64")
    span = float(ndfi_ref) - float(ndfi_floor)
    if not np.isfinite(span) or span <= 0:
        return np.zeros_like(nd, dtype="float64")
    with np.errstate(invalid="ignore"):
        sev = (float(ndfi_ref) - nd) / span
    return np.clip(sev, 0.0, 1.0)


def temporal_state(prev_class: np.ndarray, curr_class: np.ndarray,
                   next_class: np.ndarray) -> np.ndarray:
    """Classifica o estado temporal a partir da trajetoria MapBiomas t-1, t, t+1."""
    prev = np.asarray(prev_class, dtype="float64")
    curr = np.asarray(curr_class, dtype="float64")
    nxt = np.asarray(next_class, dtype="float64")
    in_dom = np.isin(curr, [3, 4])
    with np.errstate(invalid="ignore"):
        next_known = np.isfinite(nxt)
        recovering = in_dom & np.isfinite(prev) & (prev == 4) & (curr == 3)
        deforested = (in_dom & next_known & ~np.isin(nxt, [3, 4]))
        unknown_next = in_dom & ~next_known
    state = np.full(curr.shape, STATE_OUTSIDE, dtype="int8")
    state[in_dom] = STATE_INTACT
    state[in_dom & unknown_next] = STATE_UNKNOWN_NEXT
    state[recovering] = STATE_RECOVERING
    state[deforested] = STATE_DEFORESTED_NEXT
    return state


def retention_ratio(severity: np.ndarray, state: np.ndarray,
                    years_since_change: np.ndarray | None = None,
                    params: dict[str, float] | None = None) -> np.ndarray:
    """Retencao de biomassa em [r_min, 1] a partir da severidade e do estado temporal."""
    p = {**RETENTION_DEFAULTS, **(params or {})}
    sev = np.clip(np.asarray(severity, dtype="float64"), 0.0, 1.0)
    state = np.asarray(state)
    r_min = float(p["r_min"])
    ret = 1.0 - (1.0 - r_min) * np.power(sev, float(p["alpha"]))
    ret = np.clip(ret, r_min, 1.0)

    if years_since_change is not None:
        ysc = np.asarray(years_since_change, dtype="float64")
        recent = np.isfinite(ysc) & (ysc <= float(p["recent_years"]))
        ret = np.where(recent & (state == STATE_DEGRADED),
                       np.clip(ret - float(p["recent_penalty"]), r_min, 1.0), ret)

    recovering = state == STATE_RECOVERING
    ret = np.where(recovering, np.clip(ret + float(p["recovering_bonus"]), r_min, 1.0), ret)
    return ret


def estimate_degraded_agb(
    agb_potential: np.ndarray,
    ndfi: np.ndarray,
    prev_class: np.ndarray,
    curr_class: np.ndarray,
    next_class: np.ndarray,
    *,
    ndfi_ref: float,
    ndfi_floor: float = 0.0,
    years_since_change: np.ndarray | None = None,
    forest_classes: tuple[int, ...] = (3,),
    params: dict[str, float] | None = None,
    mask_outside: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Retorna ``(agb_final, retention, state)``.

    - classes florestais (padrao 3): aplica retencao por NDFI/tempo;
    - demais classes do dominio (4): mantem o potencial (sem desconto NDFI, pois NDFI baixo e
      natural em savana) — documentado como limitacao;
    - desmatado no ano seguinte (state 4): ``agb_final = NaN`` (fora do dominio temporal).
    """
    pot = np.asarray(agb_potential, dtype="float64")
    nd = np.asarray(ndfi, dtype="float64")
    cls = np.asarray(curr_class, dtype="float64")
    temporal = temporal_state(prev_class, curr_class, next_class)
    sev = degradation_severity(nd, ndfi_ref, ndfi_floor)
    forest = np.isin(cls, list(forest_classes))
    degraded_ndfi = forest & np.isfinite(nd) & (nd < float(ndfi_ref))

    # incorpora o NDFI ao rotulo: intacto/desconhecido com NDFI baixo vira degradado
    state = temporal.copy()
    relabel = np.isin(temporal, [STATE_INTACT, STATE_UNKNOWN_NEXT])
    state[relabel & degraded_ndfi] = STATE_DEGRADED

    ret = retention_ratio(sev, state, years_since_change, params)
    ret_final = np.where(forest, ret, 1.0)

    final = pot.copy()
    final[forest] = pot[forest] * ret[forest]
    if mask_outside:
        final[state == STATE_DEFORESTED_NEXT] = np.nan
        final[state == STATE_OUTSIDE] = np.nan
    # onde nao ha potencial valido, mantem NaN
    final[~np.isfinite(pot)] = np.nan
    return final, ret_final, state


def summarize_states(state: np.ndarray) -> dict[str, int]:
    """Contagem por estado (para o JSON do mapa)."""
    s = np.asarray(state)
    return {name: int((s == code).sum()) for code, name in STATE_NAMES.items()}


def default_params() -> dict[str, float]:
    return dict(RETENTION_DEFAULTS)


def describe() -> dict[str, Any]:
    """Metadados para o JSON do mapa."""
    return {
        "method": "agb_potencial * retencao(severidade_ndfi, estado_temporal)",
        "experimental": True,
        "validated_with_field": False,
        "params": default_params(),
        "states": STATE_NAMES,
    }
