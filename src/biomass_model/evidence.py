"""Aptidao da evidencia observada (T1-T5), conforme docs/66.

A classificacao nao julga se a medicao e "verdadeira": ela responde para que a
evidencia serve. A classe MapBiomas/IBGE nao entra como criterio de verdade;
entra como qualidade de atribuicao espacial.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Evidence:
    tier: str
    roles: tuple[str, ...]
    reasons: tuple[str, ...] = ()


def classify_evidence(
    *,
    has_agb: bool,
    has_area: bool,
    has_date: bool,
    coord_accuracy_m: float | None,
    has_tree_level: bool = False,
    species_only: bool = False,
    is_model_product: bool = False,
) -> Evidence:
    """Classifica a evidencia em T1-T5 e lista os papeis permitidos."""
    reasons: list[str] = []
    if is_model_product:
        return Evidence("T5", ("benchmark",), ("produto_modelado",))

    accurate = (
        coord_accuracy_m is not None
        and coord_accuracy_m == coord_accuracy_m
        and coord_accuracy_m <= 1100.0
    )
    if not accurate:
        reasons.append("coordenada_ausente_ou_maior_que_1km")
    if not has_date:
        reasons.append("data_ausente")
    if not has_area:
        reasons.append("area_ausente")

    if has_agb and has_area and has_date and accurate and not has_tree_level:
        return Evidence("T1", ("target", "validation"), tuple(reasons))

    if has_tree_level and has_area:
        # Arvores + area permitem executar a equacao e validar apos a execucao.
        return Evidence("T3" if not (has_date and accurate) else "T2",
                        ("equation", "validation"), tuple(reasons))

    if has_tree_level:
        return Evidence("T3", ("equation",), tuple(reasons))

    if has_agb:
        return Evidence("T2", ("validation",), tuple(reasons))

    if species_only:
        return Evidence("T4", ("context",), tuple(reasons))

    return Evidence("T5", ("excluded",), tuple(reasons) or ("sem_variavel_utilizavel",))


def roles_text(roles: tuple[str, ...]) -> str:
    return ";".join(roles)
