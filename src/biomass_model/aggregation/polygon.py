"""Estatísticas de AGB por polígono com área real de interseção.

O raster deve estar em CRS projetado (metros). A área de cada célula é a área geométrica no CRS;
células de borda usam a interseção entre a célula e o polígono. A incerteza agregada é estimada
por block bootstrap espacial, não por erro padrão ingênuo de pixels.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import Window
from shapely.geometry import box
from shapely.ops import unary_union
from shapely.validation import make_valid

from ..contract import (
    contract_domain,
    contract_result_status,
    contract_supported_classes,
)
from ..vegetation_mask import (
    canonical_domain_classes,
    class_group,
    class_name,
    domain_kind as _domain_kind,
    validate_domain_classes,
)


def _read_polygon(polygon: str | Path | Any) -> tuple[Any, Any]:
    import geopandas as gpd

    if isinstance(polygon, gpd.GeoDataFrame):
        gdf = polygon.copy()
    else:
        gdf = gpd.read_file(polygon)
    if gdf.empty:
        raise ValueError("polígono vazio")
    if gdf.crs is None:
        raise ValueError(
            "polígono sem CRS: declare o CRS explicitamente (não é assumido "
            "EPSG:4326)"
        )
    geoms = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        geoms.append(geom if geom.is_valid else make_valid(geom))
    if not geoms:
        raise ValueError("polígono sem geometria válida")
    return unary_union(geoms), gdf.crs


def _cell_polygon(transform: Any, row: int, col: int) -> Any:
    x0 = transform.c + col * transform.a
    x1 = x0 + transform.a
    y0 = transform.f + row * transform.e
    y1 = y0 + transform.e
    return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not mask.any():
        return float("nan")
    v = values[mask]
    w = weights[mask]
    order = np.argsort(v)
    v, w = v[order], w[order]
    cumulative = np.cumsum(w)
    half = cumulative[-1] / 2.0
    idx = int(np.searchsorted(cumulative, half, side="left"))
    idx = min(idx, len(v) - 1)
    if idx == 0:
        return float(v[0])
    prev_cum = cumulative[idx - 1]
    span = cumulative[idx] - prev_cum
    if span <= 0:
        return float(v[idx])
    fraction = (half - prev_cum) / span
    return float(v[idx - 1] + fraction * (v[idx] - v[idx - 1]))


def _block_sums(
    values: np.ndarray,
    areas_ha: np.ndarray,
    block_ids: np.ndarray,
) -> pd.DataFrame:
    df = pd.DataFrame({"v": values * areas_ha, "a": areas_ha, "block": block_ids})
    out = df.groupby("block", sort=False)[["v", "a"]].sum()
    return out


def _bootstrap(
    block_sums: pd.DataFrame,
    total_area_ha: float,
    *,
    n_boot: int,
    seed: int,
) -> dict[str, Any]:
    if len(block_sums) < 2:
        return {"ci90_mean": [None, None], "ci90_total_mg": [None, None],
                "n_boot": 0, "n_blocks": int(len(block_sums))}
    rng = np.random.default_rng(seed)
    v = block_sums["v"].to_numpy(dtype="float64")
    a = block_sums["a"].to_numpy(dtype="float64")
    means = np.empty(n_boot, dtype="float64")
    totals = np.empty(n_boot, dtype="float64")
    for i in range(n_boot):
        pick = rng.integers(0, len(v), size=len(v))
        sampled_a = a[pick].sum()
        mean = v[pick].sum() / sampled_a if sampled_a > 0 else np.nan
        means[i] = mean
        totals[i] = mean * total_area_ha if np.isfinite(mean) else np.nan
    lo_m, hi_m = np.nanquantile(means, [0.05, 0.95])
    lo_t, hi_t = np.nanquantile(totals, [0.05, 0.95])
    return {
        "ci90_mean": [float(lo_m), float(hi_m)],
        "ci90_total_mg": [float(lo_t), float(hi_t)],
        "n_boot": int(n_boot),
        "n_blocks": int(len(block_sums)),
    }


def _summarize(
    values: np.ndarray,
    areas_ha: np.ndarray,
    block_ids: np.ndarray,
    *,
    n_boot: int,
    seed: int,
) -> dict[str, Any]:
    mask = np.isfinite(values) & np.isfinite(areas_ha) & (areas_ha > 0)
    values = values[mask]
    areas = areas_ha[mask]
    blocks = block_ids[mask]
    if len(values) == 0:
        return {"n_cells": 0}
    total_area = float(areas.sum())
    total_mg = float((values * areas).sum())
    mean = total_mg / total_area if total_area > 0 else float("nan")
    median = _weighted_median(values, areas)
    sums = _block_sums(values, areas, blocks)
    boot = _bootstrap(sums, total_area, n_boot=n_boot, seed=seed)
    return {
        "n_cells": int(len(values)),
        "n_blocks": int(len(sums)),
        "area_ha": total_area,
        "mean_agbd_mg_ha": float(mean),
        "median_agbd_mg_ha": float(median),
        "total_mg": total_mg,
        "total_tg": float(total_mg / 1e6),
        **boot,
    }


def _group_stats(
    values: np.ndarray,
    areas_ha: np.ndarray,
    block_ids: np.ndarray,
    groups: np.ndarray,
    *,
    n_boot: int,
    seed: int,
    labels: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    out = []
    for code in sorted({int(g) for g in groups if np.isfinite(g)}):
        mask = groups == code
        stats = _summarize(values[mask], areas_ha[mask], block_ids[mask],
                           n_boot=n_boot, seed=seed)
        stats["code"] = code
        stats["label"] = (labels or {}).get(code, str(code))
        out.append(stats)
    return out


Z90 = 1.6448536269514722


def _uncertainty_component(
    values: np.ndarray | None,
    areas_ha: np.ndarray,
    *,
    source: str,
    reason_missing: str,
) -> dict[str, Any]:
    base = {
        "status": "not_available",
        "sd_total_mg": None,
        "sd_mean_mg_ha": None,
        "n_cells": None,
        "source": source,
        "reason": reason_missing,
    }
    if values is None:
        return base
    arr = np.asarray(values, dtype="float64")
    areas = np.asarray(areas_ha, dtype="float64")
    if len(arr) == 0 or len(arr) != len(areas):
        base["reason"] = "sem células elegíveis/ tamanho inconsistente"
        return base
    if not np.isfinite(arr).all():
        base["reason"] = "valores ausentes ou nao finitos em celulas elegiveis"
        return base
    if (arr < 0).any():
        base["reason"] = "valores negativos de incerteza"
        return base
    total_area = float(areas.sum())
    sd_total = float(np.sqrt(np.sum((arr * areas) ** 2)))
    if total_area <= 0:
        base["reason"] = "area elegivel nula"
        return base
    weights = areas / total_area
    sd_mean = float(np.sqrt(np.sum((weights * arr) ** 2)))
    return {
        "status": "available",
        "sd_total_mg": sd_total,
        "sd_mean_mg_ha": sd_mean,
        "n_cells": int(len(arr)),
        "source": source,
        "reason": "propagacao em quadratura assumindo independencia entre celulas",
    }


def _load_code_table(path: str | Path | None) -> dict[int, str]:
    if path is None:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {int(item["code"]): str(item["label"]) for item in data.get("codes", [])}


def _load_code_groups(path: str | Path | None) -> dict[int, str]:
    if path is None:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {int(item["code"]): str(item.get("group", "")) for item in data.get("codes", [])}


def polygon_raster_stats(
    raster_path: str | Path,
    polygon: str | Path | Any,
    *,
    value_band: int = 1,
    class_band: int | None = None,
    fitofisionomia_band: int | None = None,
    aoa_band: int | None = None,
    degraded_band: int | None = None,
    uncertainty_band: int | None = None,
    model_uncertainty_band: int | None = None,
    uncertainty_raster: str | Path | None = None,
    model_uncertainty_raster: str | Path | None = None,
    sampling_uncertainty_mg_ha: float | None = None,
    class_raster: str | Path | None = None,
    fitofisionomia_raster: str | Path | None = None,
    aoa_raster: str | Path | None = None,
    fitofisionomia_substitute: str | None = None,
    domain_classes: Iterable[int] | None = None,
    require_domain: bool = True,
    require_aoa: bool = False,
    block_size_m: float = 5000.0,
    chunk_rows: int = 2048,
    n_boot: int = 400,
    seed: int = 42,
    fitofisionomia_codes: str | Path | None = None,
    fitofisionomia_groups: Iterable[str] | None = None,
    year: int | None = None,
    out: str | Path | None = None,
    contract: dict | None = None,
    supported_classes: Iterable[int] | None = None,
    allow_legacy_contract: bool = False,
    allow_empty_domain: bool = False,
) -> dict[str, Any]:
    """Calcula média, mediana, estoque e IC para um polígono sobre um raster de AGB."""
    if contract is not None and domain_classes is not None:
        raise ValueError(
            "polygon_raster_stats: use domain_classes ou contract, não ambos"
        )
    if contract is not None:
        domain_info = contract_domain(contract, allow_legacy=allow_legacy_contract)
        domain = domain_info["domain_classes"]
        domain_kind_value = domain_info["domain_kind"]
        legacy_contract = bool(domain_info["legacy_contract"])
        contract_supported = contract_supported_classes(contract, domain)
    else:
        if domain_classes is None:
            domain = () if allow_empty_domain else canonical_domain_classes()
        else:
            domain = validate_domain_classes(
                domain_classes, context="polygon_raster_stats",
                allow_empty=allow_empty_domain,
            )
        domain_kind_value = _domain_kind(domain)
        legacy_contract = False
        contract_supported = None
    status = contract_result_status({
        "domain_kind": domain_kind_value,
        "legacy_contract": legacy_contract,
    })
    if status["diagnostic_only"]:
        status["warning"] = (
            "RESULTADO DIAGNÓSTICO (contrato legado/domínio vazio): "
            "não é produto oficial validado."
        )
    if supported_classes is not None:
        supported = validate_domain_classes(
            supported_classes,
            context="polygon_raster_stats.supported_classes", allow_empty=True,
        )
        if supported and domain and not set(supported) <= set(domain):
            raise ValueError(
                "polygon_raster_stats.supported_classes contém classes fora do domínio"
            )
    else:
        supported = contract_supported
    effective_require_domain = bool(require_domain and domain)
    geom, geom_crs = _read_polygon(polygon)
    with rasterio.open(raster_path) as src:
        if src.crs is None:
            raise ValueError("raster sem CRS")
        if src.crs.is_geographic:
            raise ValueError(
                "polygon_raster_stats exige raster em CRS projetado (metros); "
                "reprojete o mapa antes da agregação"
            )
        if not (src.transform.b == 0 and src.transform.d == 0):
            raise ValueError("raster rotacionado não suportado")
        raster_crs = src.crs
        aux = {}
        for name, path in (("class", class_raster), ("fitofisionomia", fitofisionomia_raster),
                           ("aoa", aoa_raster),
                           ("uncertainty", uncertainty_raster),
                           ("model_uncertainty", model_uncertainty_raster)):
            if path is None:
                continue
            ds = rasterio.open(path)
            if (ds.crs != src.crs or ds.transform != src.transform
                    or ds.width != src.width or ds.height != src.height):
                ds.close()
                raise ValueError(f"raster auxiliar {name} não está alinhado ao raster de AGB")
            aux[name] = ds
        geom_r = geom
        if geom_crs != raster_crs:
            import geopandas as gpd

            geom_r = gpd.GeoSeries([geom], crs=geom_crs).to_crs(raster_crs).iloc[0]

        window = rasterio.windows.from_bounds(*geom_r.bounds, transform=src.transform)
        col_off = max(0, int(np.floor(window.col_off)))
        row_off = max(0, int(np.floor(window.row_off)))
        col_end = min(src.width, int(np.ceil(window.col_off + window.width)))
        row_end = min(src.height, int(np.ceil(window.row_off + window.height)))
        if col_end <= col_off or row_end <= row_off:
            raise ValueError("polígono fora da extensão do raster")

        cell_area_m2 = abs(src.transform.a * src.transform.e)
        cell_area_ha = cell_area_m2 / 10000.0
        block_cells = max(1, int(round(block_size_m / max(abs(src.transform.a), abs(src.transform.e)))))
        raster_extent = box(src.bounds.left, src.bounds.bottom,
                            src.bounds.right, src.bounds.top)
        overlap_geom = geom_r.intersection(raster_extent)
        inside_area_ha = (float(overlap_geom.area / 10000.0)
                          if not overlap_geom.is_empty else 0.0)

        values_parts: list[np.ndarray] = []
        areas_parts: list[np.ndarray] = []
        blocks_parts: list[np.ndarray] = []
        class_parts: list[np.ndarray] = []
        fit_parts: list[np.ndarray] = []
        aoa_parts: list[np.ndarray] = []
        u_target_parts: list[np.ndarray] = []
        u_model_parts: list[np.ndarray] = []
        has_unc_target = uncertainty_band is not None or uncertainty_raster is not None
        has_unc_model = (
            model_uncertainty_band is not None or model_uncertainty_raster is not None
        )
        if fitofisionomia_substitute not in (None, "mapbiomas_groups_temporary"):
            raise ValueError(
                "fitofisionomia_substitute deve ser None ou 'mapbiomas_groups_temporary'"
            )
        polygon_area_ha = float(geom_r.area / 10000.0)
        reason_area = {
            "outside_domain_class": 0.0, "unsupported_class": 0.0,
            "degraded_ndfi": 0.0, "outside_aoa": 0.0, "nodata_or_cloud": 0.0,
        }
        zero_cells = 0
        zero_area_ha = 0.0
        unsupported_class_area: dict[int, float] = {}
        has_class = class_band is not None or class_raster is not None
        has_aoa = aoa_band is not None or aoa_raster is not None

        for start_row in range(row_off, row_end, chunk_rows):
            height = min(chunk_rows, row_end - start_row)
            width = col_end - col_off
            win = Window(col_off, start_row, width, height)
            bands = [value_band]
            for band, raster in ((class_band, class_raster),
                                 (fitofisionomia_band, fitofisionomia_raster),
                                 (aoa_band, aoa_raster),
                                 (uncertainty_band, uncertainty_raster),
                                 (model_uncertainty_band, model_uncertainty_raster),
                                 (degraded_band, None)):
                if band is not None and raster is None and band not in bands:
                    bands.append(band)
            array = src.read(bands, window=win, masked=True).astype("float64")
            data = {band: array[i].filled(np.nan) for i, band in enumerate(bands)}
            value = data[value_band]
            transform = src.window_transform(win)
            shape = (height, width)
            # Todas as celulas candidatas: qualquer celula tocada pelo poligono,
            # inclusive as de borda cujo centro cai fora dele.
            inside = geometry_mask([geom_r], out_shape=shape, transform=transform,
                                   invert=True, all_touched=True)
            boundary = geometry_mask([geom_r.boundary], out_shape=shape, transform=transform,
                                     invert=True, all_touched=True)
            cell_areas = np.zeros(shape, dtype="float64")
            cell_areas[inside] = cell_area_ha
            boundary_rows, boundary_cols = np.nonzero(inside & boundary)
            for r, c in zip(boundary_rows.tolist(), boundary_cols.tolist()):
                intersection = _cell_polygon(transform, r, c).intersection(geom_r)
                cell_areas[r, c] = (float(intersection.area / 10000.0)
                                    if not intersection.is_empty else 0.0)
            inside &= cell_areas > 0
            valid = inside & np.isfinite(value)

            def aux_array(name, band):
                if name in aux:
                    return aux[name].read(1, window=win, masked=True).astype("float64").filled(np.nan)
                if band is not None:
                    return data[band]
                return np.full(shape, np.nan)

            klass = aux_array("class", class_band)
            klass_finite = (np.isfinite(klass) if has_class
                            else np.ones(shape, dtype=bool))
            class_in_domain = (np.isin(klass, list(domain)) if has_class
                               else np.ones(shape, dtype=bool))
            supported_mask = np.ones(shape, dtype=bool)
            if has_class and effective_require_domain:
                valid &= klass_finite & class_in_domain
                if supported is not None:
                    supported_mask = np.isin(klass, list(supported))
                    valid &= supported_mask
            fitofisionomia = aux_array("fitofisionomia", fitofisionomia_band)
            aoa = aux_array("aoa", aoa_band)
            unc_target = aux_array("uncertainty", uncertainty_band)
            unc_model = aux_array("model_uncertainty", model_uncertainty_band)
            if (aoa_band is not None or aoa_raster is not None) and require_aoa:
                valid &= aoa > 0.5

            # Exclusoes por motivo usam a area real de interseccao celula-poligono;
            # os motivos podem se sobrepor e nao somam necessariamente a exclusao total.
            degraded = data[degraded_band] if degraded_band is not None else np.zeros(shape)
            not_class = (inside & has_class & klass_finite & ~class_in_domain
                         if effective_require_domain else np.zeros(shape, dtype=bool))
            not_supported = np.zeros(shape, dtype=bool)
            if has_class and effective_require_domain and supported is not None:
                not_supported = (
                    inside & klass_finite & class_in_domain & ~supported_mask
                )
            missing_class = (inside & has_class & ~klass_finite
                             if effective_require_domain else np.zeros(shape, dtype=bool))
            is_deg = (inside & (degraded > 0.5)
                      if degraded_band is not None else np.zeros(shape, dtype=bool))
            not_aoa = (inside & (aoa <= 0.5)
                       if (has_aoa and require_aoa) else np.zeros(shape, dtype=bool))
            nodata = (inside & (~np.isfinite(value) | missing_class)
                      & ~not_class & ~not_supported & ~is_deg & ~not_aoa)
            reason_area["outside_domain_class"] += float(cell_areas[not_class].sum())
            reason_area["unsupported_class"] += float(cell_areas[not_supported].sum())
            if hasattr(not_supported, "any") and not_supported.any():
                for code_value, area_value in zip(
                    klass[not_supported], cell_areas[not_supported]
                ):
                    if np.isfinite(code_value) and area_value > 0:
                        code_int = int(code_value)
                        unsupported_class_area[code_int] = (
                            unsupported_class_area.get(code_int, 0.0)
                            + float(area_value)
                        )
            reason_area["degraded_ndfi"] += float(cell_areas[is_deg].sum())
            reason_area["outside_aoa"] += float(cell_areas[not_aoa].sum())
            reason_area["nodata_or_cloud"] += float(cell_areas[nodata].sum())

            zero_mask = valid & (value == 0.0)
            zero_cells += int(zero_mask.sum())
            zero_area_ha += float(cell_areas[zero_mask].sum())

            rows, cols = np.nonzero(valid)
            if len(rows):
                global_rows = start_row + rows
                global_cols = col_off + cols
                block_ids = (global_rows // block_cells).astype("int64") * 10_000_000 + (
                    global_cols // block_cells
                )
                values_parts.append(value[rows, cols])
                areas_parts.append(cell_areas[rows, cols])
                blocks_parts.append(block_ids)
                class_parts.append(klass[rows, cols])
                if fitofisionomia_band is not None or fitofisionomia_raster is not None:
                    fit_parts.append(fitofisionomia[rows, cols])
                if aoa_band is not None or aoa_raster is not None:
                    aoa_parts.append(aoa[rows, cols])
                if has_unc_target:
                    u_target_parts.append(unc_target[rows, cols])
                if has_unc_model:
                    u_model_parts.append(unc_model[rows, cols])

    for ds in aux.values():
        ds.close()

    if not values_parts:
        raise ValueError("nenhuma célula válida no polígono após os filtros")

    values = np.concatenate(values_parts)
    areas_ha = np.concatenate(areas_parts)
    block_ids = np.concatenate(blocks_parts)
    classes = np.concatenate(class_parts) if class_parts else np.full(len(values), np.nan)
    fits = np.concatenate(fit_parts) if fit_parts else np.full(len(values), np.nan)
    aoa = np.concatenate(aoa_parts) if aoa_parts else np.full(len(values), np.nan)
    u_target = (np.concatenate(u_target_parts) if u_target_parts else None)
    u_model = (np.concatenate(u_model_parts) if u_model_parts else None)

    if fitofisionomia_groups and (fitofisionomia_band is not None or fitofisionomia_raster is not None):
        groups_map = _load_code_groups(fitofisionomia_codes)
        fit_groups = np.array([
            groups_map.get(int(code), "") if np.isfinite(code) else "" for code in fits
        ])
        keep = np.isin(fit_groups, list(fitofisionomia_groups))
        values, areas_ha, block_ids = values[keep], areas_ha[keep], block_ids[keep]
        classes, fits, aoa = classes[keep], fits[keep], aoa[keep]
        if u_target is not None:
            u_target = u_target[keep]
        if u_model is not None:
            u_model = u_model[keep]
        if len(values) == 0:
            raise ValueError("nenhuma célula válida após o filtro de grupos fitofisionômicos")

    overall = _summarize(values, areas_ha, block_ids, n_boot=n_boot, seed=seed)
    aoa_fraction = float(
        (areas_ha[aoa > 0.5].sum() / areas_ha.sum())
        if (aoa_band is not None or aoa_raster is not None) and areas_ha.sum() > 0
        else np.nan
    )
    by_class = _group_stats(values, areas_ha, block_ids, classes,
                            n_boot=n_boot, seed=seed) \
        if (class_band is not None or class_raster is not None) else []
    fit_labels = _load_code_table(fitofisionomia_codes)
    by_fit = _group_stats(values, areas_ha, block_ids, fits,
                          n_boot=n_boot, seed=seed, labels=fit_labels) \
        if (fitofisionomia_band is not None or fitofisionomia_raster is not None) else []

    # R-13: decomposicao da incerteza agregada (componentes independentes)
    components: dict[str, dict[str, Any]] = {
        "target_equations": _uncertainty_component(
            u_target, areas_ha,
            source="uncertainty_band/raster (agb_total_uncertainty)",
            reason_missing="banda/raster de incerteza do alvo nao fornecido",
        ),
        "model": _uncertainty_component(
            u_model, areas_ha,
            source="model_uncertainty_band/raster",
            reason_missing="banda/raster de incerteza de modelo nao fornecido",
        ),
    }
    if sampling_uncertainty_mg_ha is None:
        components["sampling_disaggregation"] = {
            "status": "not_available", "sd_total_mg": None,
            "sd_mean_mg_ha": None, "n_cells": None,
            "source": "sampling_uncertainty_mg_ha",
            "reason": "componente de amostragem/desagregacao nao fornecido",
        }
    else:
        sampling_value = float(sampling_uncertainty_mg_ha)
        if not np.isfinite(sampling_value) or sampling_value < 0:
            components["sampling_disaggregation"] = {
                "status": "not_available", "sd_total_mg": None,
                "sd_mean_mg_ha": None, "n_cells": None,
                "source": "sampling_uncertainty_mg_ha",
                "reason": "valor de amostragem/desagregacao invalido",
            }
        else:
            components["sampling_disaggregation"] = {
                "status": "available",
                "sd_total_mg": float(abs(sampling_value) * areas_ha.sum()),
                "sd_mean_mg_ha": float(abs(sampling_value)),
                "n_cells": int(len(areas_ha)),
                "source": "sampling_uncertainty_mg_ha (escalar)",
                "reason": "sd_total = sd_densidade * area_elegivel",
            }
    spatial_ci_total = overall.get("ci90_total_mg")
    spatial_ci_mean = overall.get("ci90_mean")
    if (spatial_ci_total and spatial_ci_total[0] is not None
            and spatial_ci_total[1] is not None
            and spatial_ci_mean and spatial_ci_mean[0] is not None
            and spatial_ci_mean[1] is not None
            and int(overall.get("n_boot") or 0) > 0):
        components["spatial_block_bootstrap"] = {
            "status": "available",
            "sd_total_mg": float((spatial_ci_total[1] - spatial_ci_total[0])
                                 / (2.0 * Z90)),
            "sd_mean_mg_ha": float((spatial_ci_mean[1] - spatial_ci_mean[0])
                                   / (2.0 * Z90)),
            "ci90_total_mg": list(spatial_ci_total),
            "ci90_mean": list(spatial_ci_mean),
            "method": "block_bootstrap", "seed": seed,
            "n_boot": overall.get("n_boot"), "n_blocks": overall.get("n_blocks"),
            "source": "bootstrap espacial por blocos das predicoes",
            "reason": "sd derivado do IC90 bootstrap ((hi-lo)/(2*z90)); cobre "
                      "variabilidade espacial, nao calibracao/alometria",
        }
    else:
        components["spatial_block_bootstrap"] = {
            "status": "not_available", "sd_total_mg": None,
            "sd_mean_mg_ha": None, "method": "block_bootstrap", "seed": seed,
            "n_boot": overall.get("n_boot"), "n_blocks": overall.get("n_blocks"),
            "source": "bootstrap espacial por blocos das predicoes",
            "reason": "bootstrap indisponivel (n_boot=0 ou <2 blocos)",
        }
    covered = [name for name, comp in components.items()
               if comp["status"] == "available"]
    not_covered = [name for name, comp in components.items()
                   if comp["status"] != "available"]
    if covered:
        sd_total_comb = float(np.sqrt(sum(
            float(components[name]["sd_total_mg"]) ** 2 for name in covered
        )))
        sd_mean_comb = float(np.sqrt(sum(
            float(components[name]["sd_mean_mg_ha"]) ** 2 for name in covered
        )))
        total_mg = overall.get("total_mg")
        mean_agb = overall.get("mean_agbd_mg_ha")
        combined = {
            "status": "available",
            "method": "quadratura_componentes_independentes",
            "seed": seed,
            "components_used": covered,
            "components_excluded": not_covered,
            "sd_total_mg": sd_total_comb,
            "sd_mean_mg_ha": sd_mean_comb,
            "ci90_total_mg": (
                [float(total_mg) - Z90 * sd_total_comb,
                 float(total_mg) + Z90 * sd_total_comb]
                if total_mg is not None and np.isfinite(total_mg) else [None, None]
            ),
            "ci90_mean": (
                [float(mean_agb) - Z90 * sd_mean_comb,
                 float(mean_agb) + Z90 * sd_mean_comb]
                if mean_agb is not None and np.isfinite(mean_agb) else [None, None]
            ),
            "note": "assume independencia entre componentes; IC normal com z90="
                    f"{Z90}; espacial vem do bootstrap por blocos",
        }
    else:
        combined = {
            "status": "not_available",
            "method": "quadratura_componentes_independentes",
            "seed": seed,
            "components_used": [],
            "components_excluded": not_covered,
            "sd_total_mg": None, "sd_mean_mg_ha": None,
            "ci90_total_mg": None, "ci90_mean": None,
            "note": "nenhum componente de incerteza disponivel; nunca usar zero "
                    "para componente ausente",
        }
    uncertainty_block = {
        "method": "decomposicao_componentes_independentes + block_bootstrap",
        "seed": seed,
        "covered_components": covered,
        "not_covered_components": not_covered,
        "components": components,
        "combined": combined,
        "limitations": [
            "Componentes ausentes aparecem como status='not_available' com "
            "sd_total_mg/sd_mean_mg_ha nulos; nunca zero.",
            "A propagacao em quadratura assume independencia entre componentes; "
            "correlacoes nao sao modeladas.",
            "O componente espacial cobre variabilidade espacial das predicoes, "
            "nao erro de referencia, alometria ou calibracao.",
        ],
    }

    by_substitute: list[dict[str, Any]] = []
    substitute_name = None
    substitute_source = None
    if fitofisionomia_substitute == "mapbiomas_groups_temporary":
        if not has_class:
            raise ValueError(
                "fitofisionomia_substitute exige class_band ou class_raster"
            )
        group_values = np.array([
            class_group(code) if np.isfinite(code) else "unknown"
            for code in classes
        ], dtype=object)
        for group_label in sorted(set(group_values)):
            mask = group_values == group_label
            stats = _summarize(values[mask], areas_ha[mask], block_ids[mask],
                               n_boot=n_boot, seed=seed)
            stats["label"] = str(group_label)
            stats["code"] = None
            by_substitute.append(stats)
        substitute_name = "mapbiomas_groups_temporary"
        substitute_source = (
            "crosswalk declarado vegetation_mask.class_group "
            "(MapBiomas -> grupo); NAO e fitofisionomia IBGE"
        )

    reason_area_ha = {k: float(v) for k, v in reason_area.items()}
    has_fit = (fitofisionomia_band is not None
               or fitofisionomia_raster is not None)
    unsupported_detail: list[dict[str, Any]] = []
    if has_class and supported is not None:
        supported_set = set(int(c) for c in supported)
        for code in sorted(int(c) for c in domain):
            if code in supported_set:
                continue
            area = float(unsupported_class_area.get(code, 0.0))
            unsupported_detail.append({
                "code": code,
                "label": class_name(code),
                "status": "sem_calculo",
                "calculation": False,
                "area_ha": area,
                "reason": (
                    "classe sem suporte amostral no contrato; sem cálculo "
                    "(política final por classe é R-11)"
                ),
            })
    analyzed_area_ha = float(overall.get("area_ha", np.nan))
    degraded_area_ha = float(reason_area_ha.get("degraded_ndfi", 0.0))
    outside_raster_ha = float(max(0.0, polygon_area_ha - inside_area_ha))
    excluded_inside_raster_ha = float(
        max(0.0, inside_area_ha - analyzed_area_ha)
    )
    zero_fraction = (float(zero_area_ha / analyzed_area_ha)
                     if analyzed_area_ha and analyzed_area_ha > 0 else np.nan)
    limitations = [
        "Os campos de topo ci90_mean/ci90_total_mg sao o bootstrap espacial; "
        "uncertainty.combined decompoe target_equations/model/"
        "sampling_disaggregation/spatial_block_bootstrap e declara componentes "
        "ausentes como not_available (nunca zero).",
        "Área elegível depende da máscara de domínio/AOA do raster e usa a "
        "interseção geométrica célula-polígono, inclusive em células cujo centro "
        "cai fora do polígono.",
        "Zero de AGB é valor válido e permanece nas estatísticas; é reportado "
        "separadamente de NoData, área fora do domínio e área fora do raster.",
        "Fora do domínio, classe sem suporte amostral e NoData são categorias "
        "distintas; quando supported_classes não é informado, o suporte é desconhecido.",
        "Área por motivo usa a mesma interseção real, mas os motivos podem se "
        "sobrepor e não somam necessariamente a exclusão total.",
        "Área fora da extensão do raster é reportada como outside_raster_ha e não "
        "entra em area_analyzed_ha.",
    ]
    if not has_fit:
        limitations.append(
            "Relatório por fitofisionomia não foi gerado: exige raster IBGE "
            "explícito (fitofisionomia_raster/band + códigos); não é derivado de "
            "MapBiomas (R-24)."
        )
    if supported is not None and unsupported_detail:
        limitations.append(
            "Classes sem suporte amostral no contrato estão listadas em "
            "unsupported_classes com status 'sem_calculo' e área; a política final "
            "por classe é R-11."
        )
    if substitute_name is not None:
        limitations.append(
            "by_fitofisionomia_substitute usa o substituto temporario nomeado "
            "'mapbiomas_groups_temporary' (crosswalk MapBiomas->grupo); nao e "
            "fitofisionomia IBGE e nao fecha R-24."
        )
    if status["diagnostic_only"]:
        limitations.insert(
            0,
            "Resultado diagnóstico (contrato legado/domínio vazio): "
            "não é produto oficial validado.",
        )
    result = {
        "schema_version": "polygon_raster_stats_v2",
        "raster": str(raster_path),
        "year": year,
        "polygon_crs": str(geom_crs),
        "raster_crs": str(raster_crs),
        "polygon_area_ha": polygon_area_ha,
        "raster_inside_area_ha": inside_area_ha,
        "raster_intersection_area_ha": inside_area_ha,
        "outside_raster_ha": outside_raster_ha,
        "area_analyzed_ha": analyzed_area_ha,
        "area_excluded_ha": float(max(0.0, polygon_area_ha - analyzed_area_ha)),
        "area_excluded_inside_raster_ha": excluded_inside_raster_ha,
        "zero_agb_cells": int(zero_cells),
        "zero_agb_area_ha": float(zero_area_ha),
        "zero_agb_fraction": zero_fraction,
        "nodata_area_ha": float(reason_area_ha.get("nodata_or_cloud", 0.0)),
        "outside_domain_area_ha": float(
            reason_area_ha.get("outside_domain_class", 0.0)
        ),
        "unsupported_area_ha": float(reason_area_ha.get("unsupported_class", 0.0)),
        "outside_aoa_area_ha": float(reason_area_ha.get("outside_aoa", 0.0)),
        "excluded_by_reason_ha": reason_area_ha,
        "degraded_area_ha": degraded_area_ha,
        "degraded_fraction": (degraded_area_ha / inside_area_ha
                              if inside_area_ha > 0 else np.nan),
        "analyzed_fraction": (analyzed_area_ha / inside_area_ha
                              if inside_area_ha > 0 else np.nan),
        "mean_agbd_mg_ha": overall.get("mean_agbd_mg_ha"),
        "median_agbd_mg_ha": overall.get("median_agbd_mg_ha"),
        "total_mg": overall.get("total_mg"),
        "total_tg": overall.get("total_tg"),
        "ci90_mean": overall.get("ci90_mean"),
        "ci90_total_mg": overall.get("ci90_total_mg"),
        "n_cells": overall.get("n_cells"),
        "n_blocks": overall.get("n_blocks"),
        "aoa_fraction": aoa_fraction,
        "by_class": by_class,
        "by_fitofisionomia": by_fit,
        "value_band": value_band,
        "class_band": class_band,
        "fitofisionomia_band": fitofisionomia_band,
        "aoa_band": aoa_band,
        "degraded_band": degraded_band,
        "fitofisionomia_groups": list(fitofisionomia_groups) if fitofisionomia_groups else None,
        "domain_classes": list(domain) if domain else None,
        "domain_kind": domain_kind_value,
        "domain_enforced": bool(effective_require_domain and has_class),
        "legacy_contract": legacy_contract,
        **status,
        "supported_classes": None if supported is None else list(supported),
        "supported_classes_status": (
            "declared" if supported is not None else "unknown"
        ),
        "unsupported_classes": unsupported_detail,
        "fitofisionomia_source": "ibge_raster" if has_fit else None,
        "by_fitofisionomia_status": "ok" if has_fit else "not_provided",
        "fitofisionomia_substitute": substitute_name,
        "fitofisionomia_substitute_version": (
            "mapbiomas_groups_temporary_v1" if substitute_name else None
        ),
        "fitofisionomia_substitute_is_ibge": False,
        "fitofisionomia_substitute_source": substitute_source,
        "by_fitofisionomia_substitute": by_substitute,
        "uncertainty": uncertainty_block,
        "block_size_m": block_size_m,
        "n_boot": n_boot,
        "limitations": limitations,
    }
    if out:
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
