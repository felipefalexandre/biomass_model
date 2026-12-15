"""Política versionada de suporte amostral mínimo por classe (R-11 / D-T9).

Uma classe é considerada "suportada" quando aparece com pelo menos
``MIN_SUPPORT_N`` linhas no CSV de treino congelado do modelo (contagem por
classe dentro daquele CSV/bioma). Classes presentes abaixo do limiar e classes
do domínio ausentes do CSV ficam sem suporte e recebem "sem cálculo" no
Produto C (área e motivo no relatório), nunca uma estimativa silenciosa.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

SUPPORT_POLICY_VERSION = "support_min_n_v1"
MIN_SUPPORT_N = 3


def support_policy(min_support_n: int = MIN_SUPPORT_N) -> dict[str, Any]:
    """Descrição versionada da política de suporte mínimo."""
    n = int(min_support_n)
    if n < 1:
        raise ValueError("min_support_n deve ser >= 1")
    return {
        "version": SUPPORT_POLICY_VERSION,
        "min_support_n": n,
        "threshold_basis": (
            "linhas por classe no CSV de treino congelado do modelo "
            "(classes fora do domínio canônico não contam)"
        ),
        "rule": (
            f"classe suportada se n >= {n}; n < {n} ou classe ausente => "
            "sem suporte / sem cálculo"
        ),
    }


def class_support_detail(
    counts: Mapping[int, int],
    *,
    min_n: int = MIN_SUPPORT_N,
    domain_classes: Sequence[int] | None = None,
) -> dict[str, Any]:
    """Classifica classes em supported / below_threshold / absent.

    ``counts`` deve conter contagens por código inteiro (ex.: observadas no CSV).
    Classes fora de ``domain_classes`` (quando informado) são ignoradas.
    """
    if int(min_n) < 1:
        raise ValueError("min_n deve ser >= 1")
    clean_counts = {int(k): int(v) for k, v in counts.items() if v is not None}
    if domain_classes is not None:
        domain = [int(c) for c in domain_classes]
        domain_set = set(domain)
        clean_counts = {k: v for k, v in clean_counts.items() if k in domain_set}
    else:
        domain = sorted(clean_counts)
    supported = sorted(c for c, v in clean_counts.items() if v >= int(min_n))
    below = sorted(c for c, v in clean_counts.items() if 0 < v < int(min_n))
    absent = sorted(c for c in domain if c not in clean_counts)
    return {
        "policy_version": SUPPORT_POLICY_VERSION,
        "min_support_n": int(min_n),
        "counts": {str(k): int(clean_counts[k]) for k in sorted(clean_counts)},
        "supported": supported,
        "below_threshold": below,
        "absent": absent,
        "unsupported": sorted(set(below) | set(absent)),
    }


def supported_classes_from_counts(
    counts: Mapping[int, int],
    *,
    min_n: int = MIN_SUPPORT_N,
    domain_classes: Sequence[int] | None = None,
) -> tuple[int, ...]:
    """Retorna as classes com contagem >= ``min_n`` (dentro do domínio, se dado)."""
    detail = class_support_detail(
        counts, min_n=min_n, domain_classes=domain_classes,
    )
    return tuple(detail["supported"])


__all__ = [
    "MIN_SUPPORT_N",
    "SUPPORT_POLICY_VERSION",
    "class_support_detail",
    "support_policy",
    "supported_classes_from_counts",
]
