"""Classes MapBiomas e máscara de vegetação do produto.

Escopo decidido em 2026-12-11 (ADR-0038, docs/120–123): o produto cobre **todas
as classes de vegetação** (naturais, pastagem e agricultura em geral) e exclui
água, área urbanizada, mineração, solo exposto e demais classes não vegetadas.

Os códigos seguem a **Coleção 11** do MapBiomas (legenda oficial em
`data/reference/mapbiomas/legend_code_mapbiomas_brazil_collection_11.csv`). A
lista é explícita para permitir auditoria; códigos desconhecidos não entram na
máscara e podem ser reportados (`group_table`).
"""

from __future__ import annotations

import numbers
from typing import Iterable

import numpy as np

#: Vegetação natural (inclui as classes novas da Coleção 11: 7, 77 e 84).
NATURAL_CLASSES = frozenset({3, 4, 5, 6, 7, 11, 12, 32, 49, 50, 77, 84})
#: Pastagem (natural ou plantada, conforme MapBiomas).
PASTURE_CLASSES = frozenset({15})
#: Agricultura em geral (silvicultura, lavouras temporárias e perenes, cana, algodão, dendê).
AGRICULTURE_CLASSES = frozenset({9, 20, 35, 39, 40, 41, 46, 47, 48, 62})
#: Mosaico de usos (agropecuária não discriminada).
MOSAIC_CLASSES = frozenset({21})
#: Classes explicitamente fora do produto.
EXCLUDED_CLASSES = frozenset({23, 24, 25, 29, 30, 31, 33, 34, 75, 91})

#: União usada na máscara de vegetação.
VEGETATION_CLASSES = frozenset(
    NATURAL_CLASSES | PASTURE_CLASSES | AGRICULTURE_CLASSES | MOSAIC_CLASSES
)

#: Grupo fino usado na harmonização de AGB total.
CLASS_GROUP = {
    3: "forest",
    6: "forest",
    49: "forest",
    5: "mangrove",
    4: "savanna",
    7: "savanna",
    12: "grassland",
    32: "grassland",
    50: "grassland",
    77: "grassland",
    11: "wetland",
    84: "wetland",
    15: "pasture",
    9: "agriculture",
    20: "agriculture",
    35: "agriculture",
    39: "agriculture",
    40: "agriculture",
    41: "agriculture",
    46: "agriculture",
    47: "agriculture",
    48: "agriculture",
    62: "agriculture",
    21: "mosaic",
}

CLASS_NAME = {
    3: "Formação Florestal",
    4: "Formação Savânica",
    5: "Mangue",
    6: "Floresta Alagável",
    7: "Savana Alagada (beta)",
    9: "Silvicultura",
    11: "Campo Alagado e Área Pantanosa",
    12: "Formação Campestre",
    15: "Pastagem",
    20: "Cana",
    21: "Mosaico de usos",
    23: "Praia, Duna e Areal",
    24: "Área Urbanizada",
    25: "Outras Áreas não Vegetadas",
    29: "Afloramento Rochoso",
    30: "Mineração",
    31: "Aquicultura",
    32: "Apicum",
    33: "Rio, Lago e Oceano",
    34: "Glaciar",
    35: "Dendê",
    39: "Soja",
    40: "Arroz",
    41: "Outras Lavouras Temporárias",
    46: "Café",
    47: "Citrus",
    48: "Outras Lavouras Perenes",
    49: "Restinga Arbórea",
    50: "Restinga Herbácea ou Arbustiva",
    62: "Algodão (beta)",
    75: "Usina Fotovoltaica",
    77: "Formação Herbáceo Arbustiva",
    84: "Marismas (beta)",
    91: "Parque eólico (beta)",
}


def class_group(code: object) -> str:
    """Grupo fino da classe; ``unknown`` para código ausente/desconhecido."""
    try:
        value = int(code)
    except (TypeError, ValueError):
        return "unknown"
    return CLASS_GROUP.get(value, "unknown")


def class_name(code: object) -> str:
    try:
        return CLASS_NAME.get(int(code), "Desconhecida")
    except (TypeError, ValueError):
        return "Desconhecida"


def canonical_domain_classes() -> tuple[int, ...]:
    """Domínio canônico do produto: todas as classes de vegetação, ordenadas.

    Fonte única: :data:`VEGETATION_CLASSES`. Não há segunda lista de domínio.
    """
    return tuple(sorted(VEGETATION_CLASSES))


def _domain_code(value: object, *, context: str) -> int:
    """Converte um código de domínio para int, rejeitando valores inválidos."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{context}: código booleano inválido: {value!r}")
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        number = float(value)
        if not np.isfinite(number) or not number.is_integer():
            raise ValueError(f"{context}: código não inteiro ou não finito: {value!r}")
        return int(number)
    raise ValueError(f"{context}: código de domínio não numérico: {value!r}")


def validate_domain_classes(
    domain_classes: Iterable | None,
    *,
    context: str = "domínio",
    allow_empty: bool = False,
) -> tuple[int, ...]:
    """Valida e normaliza uma coleção de classes de domínio.

    Fail-closed por padrão: ``None``, coleção vazia, NaN/inf, códigos não
    inteiros, classes excluídas e códigos desconhecidos levantam ``ValueError``.
    ``allow_empty=True`` é reservado a overrides explícitos de diagnóstico ou
    compatibilidade controlada. Retorna tupla ordenada e sem duplicatas.
    """
    if domain_classes is None:
        if allow_empty:
            return ()
        raise ValueError(f"{context}: domain_classes ausente (fail-closed)")
    if isinstance(domain_classes, (str, bytes)):
        raise ValueError(f"{context}: domain_classes deve ser coleção de códigos inteiros")
    try:
        items = list(domain_classes)
    except TypeError as exc:
        raise ValueError(
            f"{context}: domain_classes deve ser coleção de códigos inteiros"
        ) from exc
    if not items:
        if allow_empty:
            return ()
        raise ValueError(f"{context}: domain_classes vazio (fail-closed)")
    codes: set[int] = set()
    for value in items:
        code = _domain_code(value, context=context)
        if code not in VEGETATION_CLASSES:
            if code in EXCLUDED_CLASSES:
                raise ValueError(
                    f"{context}: classe excluída do domínio: {code} ({class_name(code)})"
                )
            raise ValueError(f"{context}: código desconhecido/não vegetação: {code}")
        codes.add(code)
    return tuple(sorted(codes))


def domain_kind(domain_classes: Iterable | None) -> str:
    """Classifica um domínio validado como ``canonical``, ``reduced`` ou ``empty_override``.

    Um override explícito como ``(3, 4)`` é sempre ``reduced`` e não é
    tratado como equivalente ao domínio canônico de produção.
    """
    codes = validate_domain_classes(
        domain_classes, context="domínio", allow_empty=True,
    )
    if not codes:
        return "empty_override"
    return "canonical" if codes == canonical_domain_classes() else "reduced"


def is_vegetation(code: object) -> bool:
    """True se a classe entra na máscara de vegetação do produto."""
    try:
        return int(code) in VEGETATION_CLASSES
    except (TypeError, ValueError, OverflowError):
        return False


def vegetation_mask(values: Iterable) -> np.ndarray:
    """Máscara booleana para um array/lista de códigos MapBiomas."""
    arr = np.asarray(list(values) if not isinstance(values, np.ndarray) else values)
    codes = np.full(arr.shape, -1, dtype="int64")
    numeric = np.isfinite(arr) if arr.dtype.kind == "f" else np.ones(arr.shape, bool)
    codes[numeric] = arr[numeric].astype("int64")
    return np.isin(codes, list(VEGETATION_CLASSES))


def group_table() -> list[dict]:
    """Tabela auditável de classes/grupos (para documentação e relatórios)."""
    rows = []
    for code in sorted(set(CLASS_NAME) | VEGETATION_CLASSES | EXCLUDED_CLASSES):
        groups = class_group(code)
        if code in EXCLUDED_CLASSES:
            group = "non_vegetation"
        elif code in PASTURE_CLASSES:
            group = "pasture"
        elif code in AGRICULTURE_CLASSES:
            group = "agriculture"
        elif code in MOSAIC_CLASSES:
            group = "mosaic"
        else:
            group = groups
        rows.append({
            "code": code,
            "name": class_name(code),
            "group": group,
            "in_vegetation": is_vegetation(code),
        })
    return rows
