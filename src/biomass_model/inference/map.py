"""Mapa anual de AGB por pixel (protótipo 1 km a partir de features anuais S2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling

from ..contract import (
    check_features,
    contract_domain,
    contract_result_status,
    contract_supported_classes,
    resolve_contract,
)
from ..features import (HISTORY_START_DEFAULT, S2_BANDS, era5_features,
                        load_era5, mapbiomas_class, terrain_features)
from ..frozen_validation import landsat_feature_dicts_for_points
from ..feature_catalog import validate_feature_columns
from ..ndfi import degradation_mask, ndfi_from_band_stack


def _domain_masks(
    cls: np.ndarray,
    domain_classes: tuple[int, ...],
    supported_classes: tuple[int, ...] | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Máscaras mutuamente distintas: fora do domínio, sem suporte e classe ausente."""
    cls = np.asarray(cls, dtype="float64")
    cls_finite = np.isfinite(cls)
    if domain_classes:
        in_domain = cls_finite & np.isin(cls, list(domain_classes))
        outside_domain = cls_finite & ~in_domain
        missing_class = ~cls_finite
    else:
        in_domain = np.zeros(cls.shape, dtype=bool)
        outside_domain = np.zeros(cls.shape, dtype=bool)
        missing_class = np.zeros(cls.shape, dtype=bool)
    if domain_classes and supported_classes is not None:
        unsupported_class = in_domain & ~np.isin(cls, list(supported_classes))
    else:
        unsupported_class = np.zeros(cls.shape, dtype=bool)
    return outside_domain, unsupported_class, missing_class


def _band_dict(arrays: np.ndarray, names: list[str]) -> dict[str, np.ndarray]:
    return {str(name).lower(): arrays[i] for i, name in enumerate(names)}


def merge_features_for_points(
    merge_nc: str | Path,
    lon: np.ndarray,
    lat: np.ndarray,
    year: int,
    *,
    causal_years: int = 10,
    start_year: int = 2000,
    end_year: int = 2025,
    windows: tuple[int, ...] = (3, 5),
) -> pd.DataFrame:
    """Features de chuva do MERGE/CPTEC para cada ponto (paridade treino↔mapa).

    Agrupa os pontos por celula de 0,1° para nao ler a serie diaria por pixel; o
    resultado e mapeado de volta para cada ponto. Requer o NetCDF diario do MERGE.
    """
    from ..datasets.merge import add_multi_year_features, build_precip_features

    lon = np.asarray(lon, dtype="float64")
    lat = np.asarray(lat, dtype="float64")
    keys = list(zip(np.round(lon, 1), np.round(lat, 1)))
    uniq = sorted(set(keys))
    key_to_i = {k: i for i, k in enumerate(uniq)}
    pts = pd.DataFrame({
        "observation_id": [f"cell_{i}" for i in range(len(uniq))],
        "lon": [k[0] for k in uniq],
        "lat": [k[1] for k in uniq],
    })
    annual = build_precip_features(
        merge_nc, pts, causal_years=causal_years,
        start_year=start_year, end_year=end_year,
    )
    multi = add_multi_year_features(annual, windows=windows)
    sel = multi[multi["year"] == int(year)].copy()
    sel = sel.set_index("observation_id")
    clim_cols = [c for c in sel.columns if c.startswith("clim_")]
    order = np.array([key_to_i[k] for k in keys], dtype="int64")
    ids = [f"cell_{i}" for i in range(len(uniq))]
    values = sel.reindex(ids)
    return pd.DataFrame(
        {c: values[c].to_numpy()[order] for c in clim_cols},
        index=range(len(lon)),
    )


def _ndfi_on_grid(ndfi_raster: str | Path, meta: dict) -> np.ndarray:
    """NDFI de um raster de data unica reamostrado para a grade do mapa.

    Aceita tanto um raster com as 6 bandas S2 (calcula NDFI por SMA) quanto um raster de
    NDFI ja pronto (banda 1). Reamostra para (h, w) de ``meta`` por media.
    """
    from rasterio.warp import reproject

    with rasterio.open(ndfi_raster) as ds:
        desc = [str(d).lower() for d in (ds.descriptions or ())]
        if all(b in desc for b in S2_BANDS):
            bands = [desc.index(b) + 1 for b in S2_BANDS]
            refl = ds.read(bands).astype("float64")
            stack = {b: refl[i] for i, b in enumerate(S2_BANDS)}
            ndfi = ndfi_from_band_stack(stack)
        else:
            ndfi = ds.read(1).astype("float64")
        src_transform, src_crs = ds.transform, ds.crs
    dst = np.full((int(meta["h"]), int(meta["w"])), np.nan, dtype="float64")
    reproject(
        source=ndfi, destination=dst, src_transform=src_transform, src_crs=src_crs,
        dst_transform=meta["transform"], dst_crs=meta["crs"],
        resampling=Resampling.average,
    )
    return dst.ravel()


def _encode_categoricals(cells: pd.DataFrame, levels: dict) -> pd.DataFrame:
    """Cria as colunas ``cat_*`` esperadas por modelos campo-first.

    Para o mapa nao ha ``biome``/``fitofisionomia_group`` explicitos: deriva-se o grupo da
    classe MapBiomas (3=forest, 4=savanna) e usa-se o unico nivel de bioma do bundle, se houver.
    """
    for col, categories in (levels or {}).items():
        if col not in cells.columns:
            if col == "fitofisionomia_group" and "mapbiomas_class" in cells:
                cls = pd.to_numeric(cells["mapbiomas_class"], errors="coerce")
                cells[col] = np.where(cls == 3, "forest",
                                      np.where(cls == 4, "savanna", "unknown"))
            elif col == "biome":
                cells[col] = categories[0] if len(categories) == 1 else "unknown"
            else:
                cells[col] = "unknown"
        values = cells[col].fillna("unknown").astype(str)
        for category in categories:
            cells[f"cat_{col}_{category}"] = (values == category).astype("float64")
    return cells


def _add_evi(cells: pd.DataFrame) -> pd.DataFrame:
    """Deriva indices espectrais a partir das bandas (mesma formula do caminho tabular).

    O raster anual nao traz EVI/SAVI/GNDVI etc., mas o modelo campo-first pode usa-los;
    derivar das bandas mantem a paridade treino<->mapa (docs/97, docs/113). Usa a mesma
    funcao do export do feature store para nao haver duas formulas. Se as bandas nao
    existirem, nao faz nada.
    """
    from ..spectral_indices import add_spectral_indices

    return add_spectral_indices(cells, prefix="s2")


def _block_mean(arr: np.ndarray, nb: int, block: int) -> np.ndarray:
    """Média de blocos block×block; ignora NaN; usa o canto superior esquerdo."""
    out = np.full((nb, nb), np.nan, dtype="float32")
    for i in range(nb):
        for j in range(nb):
            win = arr[i * block:(i + 1) * block, j * block:(j + 1) * block]
            if np.isfinite(win).any():
                out[i, j] = np.nanmean(win)
    return out


def _mb_history(mapbiomas_dir: Path, lon: np.ndarray, lat: np.ndarray,
                start: int = HISTORY_START_DEFAULT, end: int = 2018, *,
                current_year: int | None = None) -> dict[str, np.ndarray]:
    if end < start:
        end = start
    years = list(range(start, end + 1))
    series = np.stack([mapbiomas_class(mapbiomas_dir, y, lon, lat) for y in years])
    in_dom = np.isin(series, [3, 4])
    changes = (np.diff(series, axis=0) != 0).sum(axis=0)
    last = np.full(series.shape[1], -1)
    for i in range(1, len(years)):
        moved = series[i] != series[i - 1]
        last[moved] = i
    since = np.where(last >= 0, len(years) - 1 - last, len(years))
    out = {
        "mb_domain_years": in_dom.sum(axis=0).astype("float32"),
        "mb_forest_years": (series == 3).sum(axis=0).astype("float32"),
        "mb_savanna_years": (series == 4).sum(axis=0).astype("float32"),
        "mb_changes": changes.astype("float32"),
        "mb_years_since_change": since.astype("float32"),
        "mb_history_years": np.full(series.shape[1], float(len(years)), dtype="float32"),
    }
    # Paridade treino<->mapa para a trajetoria causal MapBiomas (layer mb_traj).
    from ..land_context import history_trajectory_features

    traj = history_trajectory_features(
        series.astype("float64"), years,
        int(current_year) if current_year is not None else end + 1,
    )
    for key, value in traj.items():
        out[key] = value.astype("float32")
    return out


def _mapbiomas_class_optional(raster_dir: str | Path, year: int,
                              lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Classe MapBiomas do ano, ou NaN se o raster do ano nao existir.

    Usado para a trajetoria temporal (t-1, t+1); anos futuros podem nao estar disponiveis.
    """
    path = Path(raster_dir) / f"mapbiomas_col11_{year}.tif"
    if not path.exists():
        return np.full(len(lon), np.nan, dtype="float64")
    try:
        return mapbiomas_class(raster_dir, year, lon, lat).astype("float64")
    except Exception:
        return np.full(len(lon), np.nan, dtype="float64")


def build_cell_features(annual_tif: str | Path, dem_tif: str | Path,
                        era5_nc: str | Path, mapbiomas_dir: str | Path,
                        year: int, block: int = 33, *,
                        era5_climatology: str = "causal",
                        era5_clim_years: int = 10,
                        era5_include_precip: bool = False,
                        merge_nc: str | Path | None = None,
                        merge_causal_years: int = 10,
                        landsat_tif: str | Path | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    with rasterio.open(annual_tif) as ds:
        nb = ds.width // block
        names = ds.descriptions or tuple(S2_BANDS[: ds.count])
        arrays = ds.read(out_shape=(ds.count, ds.height, ds.width))
        transform, crs = ds.transform, ds.crs
        cols, rows = np.meshgrid(np.arange(nb), np.arange(nb))
        xs = transform.c + (cols * block + block / 2) * transform.a
        ys = transform.f + (rows * block + block / 2) * transform.e
        to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        lon, lat = to_wgs.transform(xs.ravel(), ys.ravel())

    data: dict[str, np.ndarray] = {}
    for i, name in enumerate(names):
        data[f"s2_{name}"] = _block_mean(arrays[i].astype("float32"), nb, block).ravel()

    cells = pd.DataFrame({"lon": lon, "lat": lat})
    if landsat_tif is not None:
        ls_features = landsat_feature_dicts_for_points(landsat_tif, lon, lat)
        for column in ls_features.columns:
            cells[column] = ls_features[column].to_numpy()
    cells = pd.concat([cells, terrain_features(dem_tif, lon, lat)], axis=1)
    if era5_nc is not None:
        era5 = load_era5(era5_nc)
        cells = pd.concat([cells, era5_features(
            era5, lon, lat, pd.Series([f"{year}-07-01"] * len(lon)),
            climatology=era5_climatology, clim_years=era5_clim_years,
            include_precip=era5_include_precip)], axis=1)
    if merge_nc is not None:
        cells = pd.concat([cells, merge_features_for_points(
            merge_nc, lon, lat, year, causal_years=merge_causal_years)], axis=1)
    for k, v in _mb_history(Path(mapbiomas_dir), lon, lat, start=HISTORY_START_DEFAULT,
                            end=year - 1, current_year=year).items():
        cells[k] = v
    cells["mapbiomas_class"] = mapbiomas_class(mapbiomas_dir, year, lon, lat)
    cells["mb_class_prev"] = _mapbiomas_class_optional(mapbiomas_dir, year - 1, lon, lat)
    cells["mb_class_next"] = _mapbiomas_class_optional(mapbiomas_dir, year + 1, lon, lat)
    for i, name in enumerate(names):
        cells[f"s2_{name}"] = data[f"s2_{name}"]
    cells = _add_evi(cells)
    ndfi_img = ndfi_from_band_stack(_band_dict(arrays, names))
    if ndfi_img is not None:
        cells["ndfi"] = _block_mean(ndfi_img.astype("float32"), nb, block).ravel()
    cells["_nb"] = nb
    return cells, {"nb": nb, "crs": str(crs), "transform": transform,
                   "cell_size_m": abs(transform.a) * block,
                   "history_window": {"start": HISTORY_START_DEFAULT,
                                      "end": int(year) - 1},
                   "landsat_source": (str(landsat_tif)
                                      if landsat_tif is not None else None)}


def predict_map(model_path: str | Path, annual_tif: str | Path, dem_tif: str | Path,
                era5_nc: str | Path, mapbiomas_dir: str | Path, year: int,
                out: str | Path, block: int = 33,
                ndfi_threshold: float | None = 0.55,
                ndfi_forest_classes: tuple[int, ...] = (3,),
                ndfi_raster: str | Path | None = None,
                mask_degraded: bool = False,
                degradation_params: dict | None = None,
                era5_climatology: str = "causal",
                era5_clim_years: int = 10,
                era5_include_precip: bool = False,
                merge_nc: str | Path | None = None,
                merge_causal_years: int = 10,
                allow_legacy_contract: bool = False,
                landsat_tif: str | Path | None = None) -> dict[str, Any]:
    import joblib

    bundle = joblib.load(model_path)
    contract_info = {"source": "external_model", "sha256": None}
    bundle_meta = {}
    if isinstance(bundle, dict):
        model, feats = bundle["model"], bundle["features"]
        levels = bundle.get("categorical_levels", {}) or {}
        contract, contract_info = resolve_contract(bundle, model_path=model_path)
        bundle_meta = bundle.get("metadata") or {}
        bundle_aoa = bundle.get("aoa")
    else:
        model, feats = bundle, list(bundle.feature_names_in_)
        levels = {}
        contract = {}
        bundle_aoa = None
    domain_info = contract_domain(contract, allow_legacy=allow_legacy_contract)
    status = contract_result_status(domain_info)
    if status["diagnostic_only"]:
        status["warning"] = (
            "RESULTADO DIAGNÓSTICO (contrato legado/domínio vazio): "
            "não é produto oficial validado."
        )
    domain_classes = domain_info["domain_classes"]
    supported_classes = contract_supported_classes(contract, domain_classes)
    feature_validation = validate_feature_columns(feats, context="predict_map")
    cells, meta = build_cell_features(
        annual_tif, dem_tif, era5_nc, mapbiomas_dir, year, block=block,
        era5_climatology=era5_climatology, era5_clim_years=era5_clim_years,
        era5_include_precip=era5_include_precip, merge_nc=merge_nc,
        merge_causal_years=merge_causal_years, landsat_tif=landsat_tif)
    if ndfi_raster is not None:
        grid = {"h": int(meta["nb"]), "w": int(meta["nb"]),
                "transform": meta["transform"], "crs": meta["crs"]}
        cells["ndfi"] = _ndfi_on_grid(ndfi_raster, grid)
    cells = _encode_categoricals(cells, levels)

    X, finite, report = check_features(cells, feats, context="predict_map")
    clip = contract.get("prediction_clip", [0.0, 600.0])
    if domain_classes and "mapbiomas_class" not in cells.columns:
        raise ValueError(
            "predict_map: domínio do contrato exige coluna 'mapbiomas_class' "
            "(fail-closed)"
        )
    pred = np.full(len(X), np.nan, dtype="float64")
    if finite.any():
        pred[finite] = model.predict(X[finite])
    pred = np.clip(pred, clip[0], clip[1])
    s2_vf = (cells["s2_valid_fraction"].to_numpy() if "s2_valid_fraction" in cells
             else np.ones(len(cells)))
    cls = (cells["mapbiomas_class"].to_numpy(dtype="float64")
           if "mapbiomas_class" in cells.columns
           else np.full(len(cells), np.nan))
    outside_domain, unsupported_class, missing_class = _domain_masks(
        cls, domain_classes, supported_classes,
    )
    nodata = (~finite) | (s2_vf <= 0.3) | missing_class
    ndfi_layer = (cells["ndfi"].to_numpy(dtype="float64") if "ndfi" in cells
                  else np.full(len(cells), np.nan))
    degraded = np.zeros(len(cells), dtype=bool)
    if ndfi_threshold is not None and "ndfi" in cells:
        degraded = degradation_mask(cls, ndfi_layer, ndfi_threshold,
                                    forest_classes=ndfi_forest_classes)
    base_valid = ~nodata & ~outside_domain
    agb_potential = np.where(base_valid, pred, np.nan).astype("float64")

    from ..degradation import (STATE_DEFORESTED_NEXT,
                               describe as _describe_degradation,
                               estimate_degraded_agb, ndfi_reference,
                               summarize_states)
    ref_intact = ndfi_reference(ndfi_layer, cls, float(ndfi_threshold or 0.55))
    anchor = float(ndfi_threshold) if ndfi_threshold is not None else ref_intact
    prev_c = (cells["mb_class_prev"].to_numpy(dtype="float64")
              if "mb_class_prev" in cells else np.full(len(cells), np.nan))
    next_c = (cells["mb_class_next"].to_numpy(dtype="float64")
              if "mb_class_next" in cells else np.full(len(cells), np.nan))
    ysc = (cells["mb_years_since_change"].to_numpy(dtype="float64")
           if "mb_years_since_change" in cells else None)
    # O estimador de degradação usa 3/4 como classes florestais/savânicas; o
    # domínio do produto é aplicado por base_valid (fora do domínio/NoData).
    agb_estimate, retention, state = estimate_degraded_agb(
        agb_potential, ndfi_layer, prev_c, cls, next_c, ndfi_ref=anchor,
        years_since_change=ysc, forest_classes=(3,), params=degradation_params,
        mask_outside=False,
    )
    if domain_classes:
        agb_estimate = np.where(
            state == STATE_DEFORESTED_NEXT, np.nan, agb_estimate,
        )
    if mask_degraded:
        agb_final = np.where(base_valid & ~degraded, agb_estimate, np.nan)
    else:
        agb_final = agb_estimate
    valid = np.isfinite(agb_final)

    nb = int(meta["nb"])
    layers = [agb_final, valid.astype("float32"), s2_vf, ndfi_layer,
              degraded.astype("float32"), cls.astype("float32"),
              nodata.astype("float32"),
              outside_domain.astype("float32"),
              unsupported_class.astype("float32"),
              agb_potential.astype("float32"),
              np.where(valid, retention, np.nan).astype("float32"),
              state.astype("float32")]
    names = ["agbd_mg_ha", "domain_mask", "s2_valid_fraction", "ndfi",
             "degraded_mask", "mapbiomas_class", "nodata_mask",
             "outside_domain_mask", "unsupported_class_mask",
             "agbd_intact_mg_ha", "retention", "degradation_state"]
    extra = {"feature_report": report, "prediction_clip": list(clip),
             **status,
             "history_window": meta.get("history_window"),
             "landsat_source": meta.get("landsat_source"),
             "feature_validation": feature_validation,
             "n_nodata": int(nodata.sum()),
             "n_outside_domain": int(outside_domain.sum()),
             "n_unsupported_class": (int(unsupported_class.sum())
                                     if supported_classes is not None else None),
             "dropped_outside_domain": (
                 bundle_meta.get("dropped_outside_domain")
                 if bundle_meta.get("dropped_outside_domain") is not None
                 else (bundle_meta.get("reissue") or {}).get("dropped_outside_domain")
             ),
             "contract_source": contract_info.get("source"),
             "contract_sha256": contract_info.get("sha256"),
             "domain_classes": list(domain_classes) if domain_classes else None,
             "domain_kind": domain_info["domain_kind"],
             "legacy_contract": bool(domain_info["legacy_contract"]),
             "supported_classes": (None if supported_classes is None
                                   else list(supported_classes)),
             "ndfi_anchor": anchor,
             "ndfi_reference_intact": ref_intact,
             "mask_degraded": bool(mask_degraded),
             "degradation": _describe_degradation(),
             "n_degraded_flag": int(degraded.sum()),
             "n_degraded_estimated": int(((state == 2) & valid).sum()),
             "degradation_states": summarize_states(state)}
    if bundle_aoa:
        from ..applicability import score_aoa

        aoa_inside = np.zeros(len(X), dtype=bool)
        aoa_distance = np.full(len(X), np.nan, dtype="float64")
        if finite.any():
            d, inside = score_aoa(bundle_aoa, X[finite])
            aoa_distance[finite] = d
            aoa_inside[finite] = inside
        aoa_inside = aoa_inside & valid
        layers += [aoa_inside.astype("float32"), aoa_distance]
        names += ["aoa_inside", "aoa_distance"]
        extra.update({"aoa_threshold": float(bundle_aoa["threshold"]),
                      "aoa_fraction": float(aoa_inside.mean()),
                      "n_extrapolation": int((valid & ~aoa_inside).sum())})
    profile = {
        "driver": "GTiff", "width": nb, "height": nb, "count": len(layers),
        "dtype": "float32", "crs": meta["crs"], "transform": meta["transform"],
        "compress": "deflate", "predictor": 3, "nodata": np.nan,
    }
    status_tags = {
        "BIOMASS_PRODUCT_STATUS": status["product_status"],
        "BIOMASS_DIAGNOSTIC_ONLY": "true" if status["diagnostic_only"] else "false",
        "BIOMASS_DOMAIN_KIND": str(domain_info["domain_kind"]),
        "BIOMASS_LEGACY_CONTRACT": ("true" if domain_info["legacy_contract"]
                                    else "false"),
    }
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.update_tags(**status_tags)
        for i, (layer, name) in enumerate(zip(layers, names), start=1):
            dst.write(layer.reshape(nb, nb).astype("float32"), i)
            dst.set_band_description(i, name)

    from ..qa import qa_raster_map

    if Path(out_path).exists():
        try:
            qa_info = qa_raster_map(out_path, year=year, value_band=1, class_band=6)
        except Exception as exc:  # ambiente de teste/fake pode nao ter raster legivel
            qa_info = {"schema_version": "qa_raster_v1", "status": "not_available",
                       "reason": f"{type(exc).__name__}: {exc}"}
    else:
        qa_info = {"schema_version": "qa_raster_v1", "status": "not_available",
                   "reason": "raster nao escrito no disco (fake/monkeypatch)"}
    info = {
        "year": year, "resolution_m": meta["cell_size_m"], "n_cells": int(nb * nb),
        "n_valid": int(np.isfinite(agb_final).sum()),
        "agbd_mean": float(np.nanmean(agb_final)),
        "agbd_min": float(np.nanmin(agb_final)),
        "agbd_max": float(np.nanmax(agb_final)), "out": str(out_path),
        "model": str(model_path), "features": len(feats),
        "ndfi_threshold": ndfi_threshold,
        "ndfi_forest_classes": list(ndfi_forest_classes),
        "n_degraded": int(degraded.sum()), **extra, "qa": qa_info,
        "note": ("protótipo: AGB degradada experimental (NDFI+temporal; sem campo); "
                 "treinar e validar antes de uso MRV"),
    }
    out_path.with_suffix(".json").write_text(json.dumps(info, indent=2, ensure_ascii=False),
                                             encoding="utf-8")
    return info


def build_features_30m(annual_tif, dem_tif, era5_nc, mapbiomas_dir, year, res_m=30.0, *,
                       era5_climatology: str = "causal", era5_clim_years: int = 10,
                       era5_include_precip: bool = False,
                       merge_nc: str | Path | None = None,
                       merge_causal_years: int = 10,
                       landsat_tif: str | Path | None = None):
    """Features por pixel de 30 m (S2 reamostrado por media; DEM/ERA5/historico por ponto)."""
    with rasterio.open(annual_tif) as ds:
        src_res = abs(ds.transform.a)
        w = int(ds.width * src_res / res_m)
        h = int(ds.height * src_res / res_m)
        names = ds.descriptions or tuple(S2_BANDS[: ds.count])
        arr = ds.read(out_shape=(ds.count, h, w), resampling=Resampling.average)
        transform = rasterio.transform.from_origin(ds.transform.c, ds.transform.f, res_m, res_m)
        crs = ds.crs
    cols, rows = np.meshgrid(np.arange(w), np.arange(h))
    xs = transform.c + (cols + 0.5) * res_m
    ys = transform.f - (rows + 0.5) * res_m
    to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    lon, lat = to_wgs.transform(xs.ravel(), ys.ravel())

    cells = pd.DataFrame({"lon": lon, "lat": lat})
    if landsat_tif is not None:
        ls_features = landsat_feature_dicts_for_points(landsat_tif, lon, lat)
        for column in ls_features.columns:
            cells[column] = ls_features[column].to_numpy()
    cells = pd.concat([cells, terrain_features(dem_tif, lon, lat)], axis=1)
    if era5_nc is not None:
        era5 = load_era5(era5_nc)
        cells = pd.concat([cells, era5_features(
            era5, lon, lat, pd.Series([f"{year}-07-01"] * len(lon)),
            climatology=era5_climatology, clim_years=era5_clim_years,
            include_precip=era5_include_precip)], axis=1)
    if merge_nc is not None:
        cells = pd.concat([cells, merge_features_for_points(
            merge_nc, lon, lat, year, causal_years=merge_causal_years)], axis=1)
    for k, v in _mb_history(Path(mapbiomas_dir), lon, lat, start=HISTORY_START_DEFAULT,
                            end=year - 1, current_year=year).items():
        cells[k] = v
    cells["mapbiomas_class"] = mapbiomas_class(mapbiomas_dir, year, lon, lat)
    cells["mb_class_prev"] = _mapbiomas_class_optional(mapbiomas_dir, year - 1, lon, lat)
    cells["mb_class_next"] = _mapbiomas_class_optional(mapbiomas_dir, year + 1, lon, lat)
    for i, name in enumerate(names):
        cells[f"s2_{name}"] = arr[i].ravel().astype("float32")
    cells = _add_evi(cells)
    ndfi_img = ndfi_from_band_stack(_band_dict(arr, names))
    if ndfi_img is not None:
        cells["ndfi"] = ndfi_img.ravel()
    return cells, {"w": w, "h": h, "crs": str(crs), "transform": transform,
                   "history_window": {"start": HISTORY_START_DEFAULT,
                                      "end": int(year) - 1},
                   "landsat_source": (str(landsat_tif)
                                      if landsat_tif is not None else None)}


def predict_map_30m(model_path, annual_tif, dem_tif, era5_nc, mapbiomas_dir, year,
                    out, res_m=30.0, chunk=100_000, training_csv=None,
                    residual_csv=None, ndfi_threshold: float | None = 0.55,
                    ndfi_forest_classes: tuple[int, ...] = (3,),
                    ndfi_raster: str | Path | None = None,
                    mask_degraded: bool = False,
                    degradation_params: dict | None = None,
                    structure_rasters: dict | None = None,
                    era5_climatology: str = "causal",
                    era5_clim_years: int = 10,
                    era5_include_precip: bool = False,
                    merge_nc: str | Path | None = None,
                    merge_causal_years: int = 10,
                    allow_legacy_contract: bool = False,
                    landsat_tif: str | Path | None = None):
    import joblib
    from scipy.spatial import cKDTree

    bundle = joblib.load(model_path)
    contract_info = {"source": "external_model", "sha256": None}
    bundle_meta = {}
    if isinstance(bundle, dict):
        model, feats = bundle["model"], bundle["features"]
        levels = bundle.get("categorical_levels", {}) or {}
        contract, contract_info = resolve_contract(bundle, model_path=model_path)
        bundle_meta = bundle.get("metadata") or {}
        bundle_aoa = bundle.get("aoa")
    else:
        model, feats = bundle, list(bundle.feature_names_in_)
        levels = {}
        contract = {}
        bundle_aoa = None
    domain_info = contract_domain(contract, allow_legacy=allow_legacy_contract)
    status = contract_result_status(domain_info)
    if status["diagnostic_only"]:
        status["warning"] = (
            "RESULTADO DIAGNÓSTICO (contrato legado/domínio vazio): "
            "não é produto oficial validado."
        )
    domain_classes = domain_info["domain_classes"]
    supported_classes = contract_supported_classes(contract, domain_classes)
    feature_validation = validate_feature_columns(feats, context="predict_map_30m")
    cells, meta = build_features_30m(
        annual_tif, dem_tif, era5_nc, mapbiomas_dir, year, res_m=res_m,
        era5_climatology=era5_climatology, era5_clim_years=era5_clim_years,
        era5_include_precip=era5_include_precip, merge_nc=merge_nc,
        merge_causal_years=merge_causal_years, landsat_tif=landsat_tif)
    if ndfi_raster is not None:
        cells["ndfi"] = _ndfi_on_grid(ndfi_raster, meta)
    if structure_rasters:
        from ..features import sample_raster

        for name, path in structure_rasters.items():
            cells[name] = sample_raster(
                path, cells["lon"].to_numpy(float), cells["lat"].to_numpy(float),
                indexes=[1], resampling=Resampling.nearest)[:, 0]
    cells = _encode_categoricals(cells, levels)

    X, finite, report = check_features(cells, feats, context="predict_map_30m")
    clip = contract.get("prediction_clip", [0.0, 600.0])
    if domain_classes and "mapbiomas_class" not in cells.columns:
        raise ValueError(
            "predict_map_30m: domínio do contrato exige coluna 'mapbiomas_class' "
            "(fail-closed)"
        )
    pred = np.full(len(X), np.nan, dtype="float32")
    if finite.any():
        for i in range(0, len(X), chunk):
            idx = np.arange(i, min(i + chunk, len(X)))
            sel = idx[finite[idx]]
            if len(sel):
                pred[sel] = model.predict(X[sel])
    pred = np.clip(pred, clip[0], clip[1]).astype("float32")
    s2_vf = (cells["s2_valid_fraction"].to_numpy() if "s2_valid_fraction" in cells
             else np.ones(len(cells)))
    cls = (cells["mapbiomas_class"].to_numpy(dtype="float64")
           if "mapbiomas_class" in cells.columns
           else np.full(len(cells), np.nan))
    outside_domain, unsupported_class, missing_class = _domain_masks(
        cls, domain_classes, supported_classes,
    )
    nodata = (~finite) | (s2_vf <= 0.3) | missing_class
    ndfi_layer = (cells["ndfi"].to_numpy(dtype="float64") if "ndfi" in cells
                  else np.full(len(cells), np.nan))
    degraded = np.zeros(len(cells), dtype=bool)
    if ndfi_threshold is not None and "ndfi" in cells:
        degraded = degradation_mask(cls, ndfi_layer, ndfi_threshold,
                                    forest_classes=ndfi_forest_classes)
    base_valid = ~nodata & ~outside_domain
    agb_potential = np.where(base_valid, pred, np.nan).astype("float64")

    from ..degradation import (STATE_DEFORESTED_NEXT,
                               describe as _describe_degradation,
                               estimate_degraded_agb, ndfi_reference,
                               summarize_states)
    ref_intact = ndfi_reference(ndfi_layer, cls, float(ndfi_threshold or 0.55))
    anchor = float(ndfi_threshold) if ndfi_threshold is not None else ref_intact
    prev_c = (cells["mb_class_prev"].to_numpy(dtype="float64")
              if "mb_class_prev" in cells else np.full(len(cells), np.nan))
    next_c = (cells["mb_class_next"].to_numpy(dtype="float64")
              if "mb_class_next" in cells else np.full(len(cells), np.nan))
    ysc = (cells["mb_years_since_change"].to_numpy(dtype="float64")
           if "mb_years_since_change" in cells else None)
    # O estimador de degradação usa 3/4 como classes florestais/savânicas; o
    # domínio do produto é aplicado por base_valid (fora do domínio/NoData).
    agb_estimate, retention, state = estimate_degraded_agb(
        agb_potential, ndfi_layer, prev_c, cls, next_c, ndfi_ref=anchor,
        years_since_change=ysc, forest_classes=(3,), params=degradation_params,
        mask_outside=False,
    )
    if domain_classes:
        agb_estimate = np.where(
            state == STATE_DEFORESTED_NEXT, np.nan, agb_estimate,
        )
    if mask_degraded:
        agb_final = np.where(base_valid & ~degraded, agb_estimate, np.nan)
    else:
        agb_final = agb_estimate
    valid = np.isfinite(agb_final)

    layers = [agb_final, valid.astype("float32"), s2_vf, ndfi_layer,
              degraded.astype("float32"), cls.astype("float32"),
              nodata.astype("float32"),
              outside_domain.astype("float32"),
              unsupported_class.astype("float32"),
              agb_potential.astype("float32"),
              np.where(valid, retention, np.nan).astype("float32"),
              state.astype("float32")]
    names = ["agbd_mg_ha", "domain_mask", "s2_valid_fraction", "ndfi",
             "degraded_mask", "mapbiomas_class", "nodata_mask",
             "outside_domain_mask", "unsupported_class_mask",
             "agbd_intact_mg_ha", "retention", "degradation_state"]
    extra = {"feature_report": report, "prediction_clip": list(clip),
             **status,
             "history_window": meta.get("history_window"),
             "landsat_source": meta.get("landsat_source"),
             "feature_validation": feature_validation,
             "n_nodata": int(nodata.sum()),
             "n_outside_domain": int(outside_domain.sum()),
             "n_unsupported_class": (int(unsupported_class.sum())
                                     if supported_classes is not None else None),
             "dropped_outside_domain": (
                 bundle_meta.get("dropped_outside_domain")
                 if bundle_meta.get("dropped_outside_domain") is not None
                 else (bundle_meta.get("reissue") or {}).get("dropped_outside_domain")
             ),
             "contract_source": contract_info.get("source"),
             "contract_sha256": contract_info.get("sha256"),
             "domain_classes": list(domain_classes) if domain_classes else None,
             "domain_kind": domain_info["domain_kind"],
             "legacy_contract": bool(domain_info["legacy_contract"]),
             "supported_classes": (None if supported_classes is None
                                   else list(supported_classes)),
             "ndfi_anchor": anchor,
             "ndfi_reference_intact": ref_intact,
             "mask_degraded": bool(mask_degraded),
             "degradation": _describe_degradation(),
             "n_degraded_flag": int(degraded.sum()),
             "n_degraded_estimated": int(((state == 2) & valid).sum()),
             "degradation_states": summarize_states(state)}
    if bundle_aoa:
        from ..applicability import score_aoa

        aoa_inside = np.zeros(len(X), dtype=bool)
        aoa_distance = np.full(len(X), np.nan, dtype="float32")
        if finite.any():
            d, inside = score_aoa(bundle_aoa, X[finite])
            aoa_distance[finite] = d
            aoa_inside[finite] = inside
        aoa_inside = aoa_inside & valid
        layers += [aoa_inside.astype("float32"), aoa_distance]
        names += ["aoa_inside", "aoa_distance"]
        extra.update({"aoa_threshold": float(bundle_aoa["threshold"]),
                      "aoa_fraction": float(aoa_inside.mean()),
                      "n_extrapolation": int((valid & ~aoa_inside).sum())})
    elif training_csv:
        tr = pd.read_csv(training_csv)
        tr = tr[~tr["feature_na"].astype(bool)] if "feature_na" in tr else tr
        Xtr = tr.reindex(columns=feats).to_numpy(dtype="float64")
        mu = np.nanmean(Xtr, axis=0)
        sd = np.nanstd(Xtr, axis=0)
        sd[sd == 0] = 1.0
        Ztr = (Xtr - mu) / sd
        tree = cKDTree(Ztr)
        d_tr = tree.query(Ztr, k=2)[0][:, 1]
        thr = float(np.quantile(d_tr, 0.95))
        Z = (X - mu) / sd
        d_map = np.empty(len(Z), dtype="float32")
        for i in range(0, len(Z), chunk):
            d_map[i:i + chunk] = tree.query(Z[i:i + chunk], k=1)[0]
        inside = (d_map <= thr) & valid
        layers += [inside.astype("float32"), d_map]
        names += ["aoa_inside", "aoa_distance"]
        extra.update({"aoa_threshold": thr, "aoa_fraction": float(inside.mean())})
    if residual_csv:
        r = pd.read_csv(residual_csv)
        q = float((r["agbd"] - r["pred"]).abs().dropna().quantile(0.90))
        layers += [agb_final - q, agb_final + q]
        names += ["agbd_lo90", "agbd_hi90"]
        extra.update({"q90": q})

    w, h = int(meta["w"]), int(meta["h"])
    profile = {"driver": "GTiff", "width": w, "height": h, "count": len(layers),
               "dtype": "float32", "crs": meta["crs"], "transform": meta["transform"],
               "compress": "deflate", "predictor": 3, "nodata": np.nan,
               "tiled": True, "blockxsize": 256, "blockysize": 256}
    status_tags = {
        "BIOMASS_PRODUCT_STATUS": status["product_status"],
        "BIOMASS_DIAGNOSTIC_ONLY": "true" if status["diagnostic_only"] else "false",
        "BIOMASS_DOMAIN_KIND": str(domain_info["domain_kind"]),
        "BIOMASS_LEGACY_CONTRACT": ("true" if domain_info["legacy_contract"]
                                    else "false"),
    }
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.update_tags(**status_tags)
        for i, (layer, name) in enumerate(zip(layers, names), start=1):
            dst.write(layer.reshape(h, w).astype("float32"), i)
            dst.set_band_description(i, name)
    from ..qa import qa_raster_map

    if Path(out_path).exists():
        try:
            qa_info = qa_raster_map(out_path, year=year, value_band=1, class_band=6)
        except Exception as exc:  # ambiente de teste/fake pode nao ter raster legivel
            qa_info = {"schema_version": "qa_raster_v1", "status": "not_available",
                       "reason": f"{type(exc).__name__}: {exc}"}
    else:
        qa_info = {"schema_version": "qa_raster_v1", "status": "not_available",
                   "reason": "raster nao escrito no disco (fake/monkeypatch)"}
    info = {"year": year, "resolution_m": res_m, "n_pixels": int(w * h),
            "n_valid": int(np.isfinite(agb_final).sum()),
            "agbd_mean": float(np.nanmean(agb_final)),
            "agbd_min": float(np.nanmin(agb_final)),
            "agbd_max": float(np.nanmax(agb_final)), "out": str(out_path),
            "model": str(model_path), "features": len(feats),
            "bands": names, "ndfi_threshold": ndfi_threshold,
            "ndfi_forest_classes": list(ndfi_forest_classes),
            "n_degraded": int(degraded.sum()), **extra, "qa": qa_info,
            "note": ("prototipo 30 m; AGB degradada experimental (NDFI+temporal; sem campo); "
                     "AOA/IC OOF")}
    out_path.with_suffix(".json").write_text(json.dumps(info, indent=2, ensure_ascii=False),
                                             encoding="utf-8")
    return info


def add_intervals(map_tif, residual_csv, out, coverage=0.90):
    # Adiciona IC90 por pixel usando residuos OOF (colunas agbd e pred), preservando
    # todas as bandas existentes (ex.: ndfi e degraded_mask do mapa de AGB).
    import pandas as pd
    df = pd.read_csv(residual_csv)
    d = (df["agbd"] - df["pred"]).abs().dropna()
    q = float(d.quantile(coverage))
    with rasterio.open(map_tif) as src:
        arr = src.read()
        desc = list(src.descriptions or [f"band{i}" for i in range(1, src.count + 1)])
        agbd = arr[0]
        n = src.count
        profile = src.profile.copy()
        profile.update(count=n + 2)
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.open(out_path, "w", **profile) as dst:
            for i in range(n):
                dst.write(arr[i], i + 1)
                dst.set_band_description(i + 1, desc[i])
            dst.write(agbd - q, n + 1)
            dst.write(agbd + q, n + 2)
            dst.set_band_description(n + 1, "agbd_lo90")
            dst.set_band_description(n + 2, "agbd_hi90")
    return {"out": str(out), "q90": q, "coverage_nominal": coverage,
            "residual_n": int(len(d)),
            "note": "IC de residuos OOF; nao inclui erro GEDI/campo"}
