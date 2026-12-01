"""Suporte, geometria e uso espacial — sem promover o que o dado nao e.

Regra central (docs/66): um ponto continua ponto; uma parcela continua parcela;
uma celula de 1 km continua celula; um dado sem localizacao nao recebe
localizacao. O uso espacial permitido depende de suporte, area e precisao.
"""

from __future__ import annotations

SUPPORT_TYPES = {
    "tree", "point", "plot", "transect", "polygon", "raster_cell", "admin", "none",
}
SPATIAL_USES = {
    "point", "buffer", "aggregate", "distribution", "no_location",
    "not_applicable",
}


def location_accuracy_from_decimals(decimals: int | float | None) -> float:
    """Meia-celula da coordenada publicada (2 casas ~ 556,6 m)."""
    try:
        value = int(decimals)
    except (TypeError, ValueError):
        return float("nan")
    return 55660.0 / (10 ** max(value, 0))


def spatial_use(
    support_type: str,
    *,
    location_accuracy_m: float | None,
    support_area_ha: float | None,
    target_res_m: float,
) -> str:
    """Classifica o uso espacial permitido para uma resolucao-alvo.

    - point: precisao <= metade do pixel;
    - buffer: precisao <= 2 pixels (comparar com buffer, nao no pixel exato);
    - aggregate: suporte maior que o pixel, mas posicao incerta;
    - distribution: so comparacao distribucional;
    - no_location: sem localizacao utilizavel.
    """
    support = str(support_type or "none")
    if support in {"none", "tree"} and location_accuracy_m is None:
        return "no_location"
    if location_accuracy_m is None or location_accuracy_m != location_accuracy_m:
        return "no_location"
    if support == "admin":
        return "distribution"
    accuracy = float(location_accuracy_m)
    if accuracy <= 0.5 * target_res_m:
        return "point"
    if accuracy <= 2.0 * target_res_m:
        return "buffer"
    area_m2 = (float(support_area_ha) * 10_000.0
               if support_area_ha is not None and support_area_ha == support_area_ha
               else 0.0)
    if area_m2 >= target_res_m ** 2:
        return "aggregate"
    return "distribution"


def spatial_summary(
    support_type: str,
    *,
    location_accuracy_m: float | None,
    support_area_ha: float | None,
) -> dict[str, str]:
    """Uso espacial em 30 m e 1 km, para nao confundir os dois suportes."""
    return {
        "spatial_use_30m": spatial_use(
            support_type, location_accuracy_m=location_accuracy_m,
            support_area_ha=support_area_ha, target_res_m=30.0,
        ),
        "spatial_use_1km": spatial_use(
            support_type, location_accuracy_m=location_accuracy_m,
            support_area_ha=support_area_ha, target_res_m=1000.0,
        ),
    }
