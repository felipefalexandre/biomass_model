"""Linha congelada de validação histórica (pré-2017) com Landsat C2 L2.

Protocolo único entre PLOS/CEDA/FN:
- composição Landsat C2 L2: mediana ±45 dias da data do censo (QA por
  ``qa_pixel``), reamostrada para grade UTM local de 30 m centrada na parcela;
- resumo espacial: se a geometria da parcela (polígono) estiver disponível,
  usa os pixels cujo centro cai dentro do polígono (`geometry`); se só houver
  coordenada, usa janela 3×3 pixels (~90 m) e registra o suporte explicitamente;
- features: reflectância das 6 bandas, índices (mesma fórmula do projeto),
  validade/nobs, terreno (DEM no ponto, mesma definição do mapa/treino),
  MapBiomas do ano + histórico causal 2007..ano-1;
- cada linha carrega data, área, geometria/coordenada, regra de AGB, incerteza
  e flags de suporte (docs/125).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.windows import Window
from shapely import wkt as shapely_wkt
from shapely.ops import transform as shapely_transform

from .features import _coords_in_crs, mapbiomas_class, terrain_features
from .land_context import mapbiomas_history_trajectory
from .observation_features import _mapbiomas_features
from .spectral_indices import compute_indices

LANDSAT_BANDS = ("blue", "green", "red", "nir08", "swir16", "swir22")


def _same_crs_geom(geom_wkt: str, crs):
    geom = shapely_wkt.loads(geom_wkt)
    if str(crs) == "EPSG:4326":
        return geom
    transformer = Transformer.from_crs("EPSG:4326", crs, always_xy=True)

    def _proj(x, y, z=None):
        return transformer.transform(x, y)

    return shapely_transform(_proj, geom)


def raster_stats_parcel(
    raster_path: str | Path,
    *,
    geom_wkt: str | None,
    lon: float,
    lat: float,
    point_half_m: float = 15.0,
) -> dict[str, Any]:
    """Médias/desvios por banda dentro do polígono ou janela 3×3 no ponto."""
    with rasterio.open(raster_path) as ds:
        names = [str(d).lower() for d in (ds.descriptions or ())]
        if not names or not any(names):
            names = [f"band{i}" for i in range(1, ds.count + 1)]
        if geom_wkt:
            geom = _same_crs_geom(geom_wkt, ds.crs)
            minx, miny, maxx, maxy = geom.bounds
            win = rasterio.windows.from_bounds(minx, miny, maxx, maxy, ds.transform)
            win = win.round_offsets().round_lengths()
            win = win.intersection(Window(0, 0, ds.width, ds.height))
            transform = ds.window_transform(win)
            mask = rasterize(
                [(geom, 1)], out_shape=(int(win.height), int(win.width)),
                transform=transform, fill=0, dtype="uint8", all_touched=False,
            ).astype(bool)
            if not mask.any():
                mask = rasterize(
                    [(geom, 1)], out_shape=(int(win.height), int(win.width)),
                    transform=transform, fill=0, dtype="uint8", all_touched=True,
                ).astype(bool)
                touched = True
            else:
                touched = False
            data = ds.read(window=win).astype("float64")
            support_type = "polygon_mask"
            pixel_count = int(mask.sum())
        else:
            x, y = _coords_in_crs(np.array([lon]), np.array([lat]), ds.crs)[0]
            res_x, res_y = abs(ds.transform.a), abs(ds.transform.e)
            if ds.crs.is_geographic:
                mx = res_x * 111_320.0 * np.cos(np.deg2rad(lat))
                my = res_y * 110_574.0
            else:
                mx, my = res_x, res_y
            hx = max(1, int(round(point_half_m / max(mx, 1e-12))))
            hy = max(1, int(round(point_half_m / max(my, 1e-12))))
            col, row = (~ds.transform) @ (x, y)
            win = Window(int(col) - hx, int(row) - hy, 2 * hx + 1, 2 * hy + 1)
            win = win.intersection(Window(0, 0, ds.width, ds.height))
            data = ds.read(window=win).astype("float64")
            mask = np.ones((data.shape[1], data.shape[2]), dtype=bool)
            support_type = f"point_window_{2 * hx + 1}x{2 * hy + 1}"
            pixel_count = int(mask.size)
            touched = False
        pixel_area_ha = abs(ds.transform.a * ds.transform.e) / 10_000.0

    means = {}
    stds = {}
    n_valid_pixels = 0
    for i, name in enumerate(names):
        band = data[i]
        valid = mask & np.isfinite(band)
        if name in LANDSAT_BANDS or name == "nobs":
            n_valid_pixels = max(n_valid_pixels, int(valid.sum()))
        if valid.any():
            means[name] = float(np.nanmean(band[valid]))
            stds[name] = float(np.nanstd(band[valid]))
        else:
            means[name] = float("nan")
            stds[name] = float("nan")
    valid_fraction = (
        float((mask & np.isfinite(data[names.index("nir08")])).sum() / max(pixel_count, 1))
        if "nir08" in names else float("nan")
    )
    return {
        "means": means,
        "stds": stds,
        "support_type": support_type,
        "pixel_count": pixel_count,
        "n_valid_pixels": n_valid_pixels,
        "valid_fraction": valid_fraction,
        "support_area_ha": float(pixel_count * pixel_area_ha),
        "all_touched_fallback": bool(touched),
    }


def landsat_feature_dict(stats: dict[str, Any]) -> dict[str, float]:
    means = stats["means"]
    stds = stats["stds"]
    out: dict[str, float] = {}
    for band in LANDSAT_BANDS:
        value = means.get(band, np.nan)
        out[f"ls_{band}"] = float(value)
        out[f"ls_{band}_std"] = float(stds.get(band, np.nan))
    out["ls_nobs"] = float(means.get("nobs", np.nan))
    out["ls_valid_fraction"] = float(stats.get("valid_fraction", np.nan))
    bands = {"nir": means.get("nir08", np.nan)}
    for band in ("blue", "green", "red", "swir16", "swir22"):
        bands[band] = means.get(band, np.nan)

    def div(a, b):
        with np.errstate(divide="ignore", invalid="ignore"):
            value = np.true_divide(a, b)
        return float(value) if np.isfinite(value) else np.nan

    nir = bands["nir"]
    red = bands["red"]
    swir16 = bands["swir16"]
    swir22 = bands["swir22"]
    blue = bands["blue"]
    green = bands["green"]
    out["ls_ndvi"] = div(nir - red, nir + red)
    out["ls_ndmi"] = div(nir - swir16, nir + swir16)
    out["ls_ndii"] = out["ls_ndmi"]
    out["ls_nbr"] = div(nir - swir22, nir + swir22)
    out["ls_nirv"] = out["ls_ndvi"] * nir if np.isfinite(out["ls_ndvi"]) and np.isfinite(nir) else np.nan
    out["ls_evi"] = div(2.5 * (nir - red), nir + 6 * red - 7.5 * blue + 1)
    arrays = {
        key: np.array([value], dtype="float64")
        for key, value in {
            "blue": blue, "green": green, "red": red, "nir": nir,
            "swir16": swir16, "swir22": swir22,
        }.items() if np.isfinite(value)
    }
    for name, values in compute_indices(arrays).items():
        out[f"ls_{name}"] = float(values[0])
    return out


def landsat_feature_dicts_for_points(
    raster_path: str | Path,
    lon,
    lat,
    *,
    point_half_m: float = 15.0,
) -> pd.DataFrame:
    """Features ``ls_*`` para pontos no mesmo protocolo do treino Landsat.

    Reabre a janela 3x3 (``point_half_m=15`` em raster de 30 m) centrada em
    cada ponto e aplica ``landsat_feature_dict`` — paridade célula-a-célula com
    ``extract_landsat_training.py``. O raster é aberto uma vez para eficiência.
    """
    lon_arr = np.asarray(lon, dtype="float64").ravel()
    lat_arr = np.asarray(lat, dtype="float64").ravel()
    if len(lon_arr) != len(lat_arr):
        raise ValueError("lon e lat com tamanhos diferentes")
    rows: list[dict[str, Any]] = []
    with rasterio.open(raster_path) as ds:
        names = [str(d).lower() for d in (ds.descriptions or ())]
        if not names or not any(names):
            names = [f"band{i}" for i in range(1, ds.count + 1)]
        coords = _coords_in_crs(lon_arr, lat_arr, ds.crs)
        res_x, res_y = abs(ds.transform.a), abs(ds.transform.e)
        for (lon_i, lat_i), (x, y) in zip(zip(lon_arr, lat_arr), coords):
            if ds.crs.is_geographic:
                mx = res_x * 111_320.0 * np.cos(np.deg2rad(lat_i))
                my = res_y * 110_574.0
            else:
                mx, my = res_x, res_y
            hx = max(1, int(round(point_half_m / max(mx, 1e-12))))
            hy = max(1, int(round(point_half_m / max(my, 1e-12))))
            col, row = (~ds.transform) @ (x, y)
            win = Window(int(col) - hx, int(row) - hy, 2 * hx + 1, 2 * hy + 1)
            win = win.intersection(Window(0, 0, ds.width, ds.height))
            data = ds.read(window=win).astype("float64")
            mask = np.ones((data.shape[1], data.shape[2]), dtype=bool)
            means: dict[str, float] = {}
            stds: dict[str, float] = {}
            for i, name in enumerate(names):
                band = data[i]
                valid = mask & np.isfinite(band)
                if valid.any():
                    means[name] = float(np.nanmean(band[valid]))
                    stds[name] = float(np.nanstd(band[valid]))
                else:
                    means[name] = float("nan")
                    stds[name] = float("nan")
            pixel_count = int(mask.sum())
            valid_fraction = (
                float((mask & np.isfinite(data[names.index("nir08")])).sum()
                      / max(pixel_count, 1))
                if "nir08" in names else float("nan")
            )
            stats = {
                "means": means,
                "stds": stds,
                "support_type": f"point_window_{2 * hx + 1}x{2 * hy + 1}",
                "pixel_count": pixel_count,
                "valid_fraction": valid_fraction,
                "support_area_ha": float(
                    pixel_count * abs(ds.transform.a * ds.transform.e) / 10_000.0
                ),
            }
            record = landsat_feature_dict(stats)
            record["_row"] = len(rows)
            rows.append(record)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).drop(columns=["_row"])


def _polygon_majority_class(
    mapbiomas_dir: str | Path, year: int, geom_wkt: str,
) -> float:
    path = Path(mapbiomas_dir) / f"mapbiomas_col11_{int(year)}.tif"
    if not path.exists():
        return float("nan")
    with rasterio.open(path) as ds:
        geom = _same_crs_geom(geom_wkt, ds.crs)
        minx, miny, maxx, maxy = geom.bounds
        win = rasterio.windows.from_bounds(minx, miny, maxx, maxy, ds.transform)
        win = win.round_offsets().round_lengths()
        win = win.intersection(Window(0, 0, ds.width, ds.height))
        mask = rasterize(
            [(geom, 1)], out_shape=(int(win.height), int(win.width)),
            transform=ds.window_transform(win), fill=0, dtype="uint8",
            all_touched=False,
        ).astype(bool)
        data = ds.read(1, window=win)
    values = data[mask]
    values = values[values > 0]
    if not len(values):
        return float("nan")
    uniq, counts = np.unique(values, return_counts=True)
    return float(uniq[int(np.argmax(counts))])


def mapbiomas_feature_dict(
    mapbiomas_dir: str | Path,
    lon: float,
    lat: float,
    year: int,
    *,
    geom_wkt: str | None = None,
) -> dict[str, float]:
    out = _mapbiomas_features(
        mapbiomas_dir, np.array([lon]), np.array([lat]),
        np.array([float(year)]), history=True, history_start=2007,
        history_end=int(year) - 1,
    )
    result = {key: float(value[0]) for key, value in out.items()}
    point_class = result.get("mapbiomas_class", np.nan)
    poly_class = (
        _polygon_majority_class(mapbiomas_dir, int(year), geom_wkt)
        if geom_wkt else point_class
    )
    result["mapbiomas_class_point"] = point_class
    result["mapbiomas_class_polygon"] = poly_class
    result["mapbiomas_class"] = poly_class if np.isfinite(poly_class) else point_class
    trajectory = mapbiomas_history_trajectory(
        mapbiomas_dir, np.array([lon]), np.array([lat]), int(year), start_year=2007)
    for key, value in trajectory.items():
        result[key] = float(value[0])
    return result


def prepare_frozen_observations(
    *,
    plos_path: str | Path,
    ceda_path: str | Path,
    fn_obs_path: str | Path,
    fn_canonical_path: str | Path,
    plos_sites_path: str | Path | None = None,
    fn_inventory_path: str | Path | None = None,
) -> pd.DataFrame:
    """Monta a tabela de parcelas pré-2017 para PLOS/CEDA/FN com metadados."""
    from .datasets.landsat import parse_inventory_date
    from .inventory.adapters import load_ceda_manaus, load_plos2018
    from .support import location_accuracy_from_decimals
    from shapely.geometry import Point

    rows: list[dict[str, Any]] = []

    # PLOS 2018: sítios (ponto; área/suporte da parcela não informado).
    plos = load_plos2018(plos_path, usage="validation")
    sites = pd.read_csv(plos_sites_path) if plos_sites_path else pd.DataFrame()
    if len(sites):
        meta = sites.set_index("site")
    else:
        meta = pd.DataFrame()
    for _, r in plos.iterrows():
        iso = parse_inventory_date(r.get("reference_date"))
        if iso is None:
            continue
        year = int(iso[:4])
        if not (2007 <= year <= 2016):
            continue
        site_id = int(str(r["observation_id"]).split(":")[-1])
        rows.append({
            "observation_id": r["observation_id"],
            "source": "PLOS2018",
            "source_version": "Roitman2018",
            "site": str(r["site"]),
            "region": str(meta.loc[site_id, "uf"]) if site_id in meta.index else "",
            "biome": r.get("biome", "Cerrado"),
            "inventory_date": iso,
            "extraction_reference_date": iso,
            "date_source": "site_inventory_date",
            "date_precision": "day_or_month",
            "year": year,
            "lon": float(r["lon"]), "lat": float(r["lat"]),
            "geometry_wkt": Point(float(r["lon"]), float(r["lat"])).wkt,
            "geometry_type": "point",
            "geometry_source": "site_coordinate",
            "geometry_available": False,
            "parcel_area_ha": np.nan,
            "agb_mg_ha": float(r["agb_mg_ha"]),
            "agb_uncertainty_mg_ha": float(r.get("agb_uncertainty_mg_ha", np.nan)),
            "uncertainty_type": str(r.get("uncertainty_type", "")),
            "agb_rule": "published_site_agb (aboveground woody; area/support unknown)",
            "allometric_equation": str(r.get("allometric_equation", "")),
            "biomass_definition": str(r.get("biomass_definition", "")),
            "location_accuracy_m": location_accuracy_from_decimals(5),
            "license": str(r.get("license", "CC BY")),
            "citation": str(r.get("citation", "")),
            "quality_flags": "site_level_agb;area_unknown;pre2017_frozen",
        })

    # CEDA Manaus 2014: polígonos reais (100 x 60 m) no shapefile.
    ceda = load_ceda_manaus(ceda_path, usage="validation")
    import geopandas as gpd
    gdf = gpd.read_file(ceda_path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:32720")
    geo = gdf.to_crs("EPSG:4326")
    metric = gdf.to_crs("EPSG:32720")
    geo_by_plot = {str(v): geo.geometry.iloc[i] for i, v in enumerate(gdf["Plot_ID"])}
    area_by_plot = {
        str(v): float(metric.geometry.iloc[i].area / 10_000.0)
        for i, v in enumerate(gdf["Plot_ID"])
    }
    for _, r in ceda.iterrows():
        plot = str(r["observation_id"]).split(":")[-1]
        geom = geo_by_plot.get(plot)
        iso = "2014-01-01"
        rows.append({
            "observation_id": r["observation_id"],
            "source": "CEDA_MANAUS",
            "source_version": "v1.0_2014",
            "site": plot,
            "region": "Manaus-AM",
            "biome": "Amazônia",
            "inventory_date": iso,
            "extraction_reference_date": "2014-08-15",
            "date_source": "year_only_fallback_dry_season",
            "date_precision": "year",
            "year": 2014,
            "lon": float(r["lon"]), "lat": float(r["lat"]),
            "geometry_wkt": geom.wkt if geom is not None else Point(float(r["lon"]), float(r["lat"])).wkt,
            "geometry_type": "polygon" if geom is not None else "point",
            "geometry_source": "shapefile_polygon" if geom is not None else "centroid",
            "geometry_available": geom is not None,
            "parcel_area_ha": area_by_plot.get(plot, np.nan),
            "agb_mg_ha": float(r["agb_mg_ha"]),
            "agb_uncertainty_mg_ha": float(r.get("agb_uncertainty_mg_ha", np.nan)),
            "uncertainty_type": str(r.get("uncertainty_type", "")),
            "agb_rule": "ceda_plot_agb (source; equation not detailed)",
            "allometric_equation": str(r.get("allometric_equation", "")),
            "biomass_definition": str(r.get("biomass_definition", "")),
            "location_accuracy_m": location_accuracy_from_decimals(5),
            "license": str(r.get("license", "OGL")),
            "citation": str(r.get("citation", "")),
            "quality_flags": "plot_100x60m;allometry_metadata_incomplete;pre2017_frozen",
        })

    # FN 2015 (ORNL moderno): pontos de parcela; sem polígono (KMZ só tem P01,
    # ausente das parcelas com AGB).
    fn = pd.read_csv(fn_obs_path)
    canonical = pd.read_csv(fn_canonical_path) if fn_canonical_path and Path(fn_canonical_path).exists() else pd.DataFrame()
    canon_by_id = canonical.set_index("observation_id") if len(canonical) else pd.DataFrame()
    plot_dates: dict[int, str] = {}
    if fn_inventory_path and Path(fn_inventory_path).exists():
        raw = pd.read_csv(fn_inventory_path, encoding="latin-1", low_memory=False)
        if len(raw.columns) == 1 and ";" in str(raw.columns[0]):
            raw = pd.read_csv(fn_inventory_path, encoding="latin-1", sep=";", low_memory=False)
        raw.columns = [str(c).strip() for c in raw.columns]
        if "plot" in raw.columns and "date" in raw.columns:
            dates = raw[["plot", "date"]].copy()
            dates["date"] = dates["date"].astype(str).str.replace(r"\.0$", "", regex=True)
            dates = dates[dates["date"].str.match(r"^\d{8}$")]
            if len(dates):
                dates["iso"] = pd.to_datetime(dates["date"], format="%Y%m%d").dt.strftime("%Y-%m-%d")
                for plot, group in dates.groupby("plot"):
                    plot_dates[int(plot)] = str(group["iso"].mode().iloc[0])
    for _, r in fn.iterrows():
        oid = str(r["observation_id"])
        c = canon_by_id.loc[oid] if oid in getattr(canon_by_id, "index", []) else {}
        iso = str(r.get("reference_date", "2015-01-01"))[:10]
        year = int(iso[:4])
        if not (2007 <= year <= 2016):
            continue
        plot_no = None
        m_plot = re.search(r":(\d+)$", oid)
        if m_plot:
            plot_no = int(m_plot.group(1))
        if plot_no is not None and plot_no in plot_dates:
            iso = plot_dates[plot_no]
            date_source = "raw_plot_census_date"
            date_precision = "day"
        else:
            date_source = "obs_reference_date_year_only"
            date_precision = "year"
        lon, lat = float(r["lon"]), float(r["lat"])
        rows.append({
            "observation_id": oid,
            "source": "ORNL_MODERN_FN2015",
            "source_version": "FN_A01_2015",
            "site": str(r.get("site", oid)),
            "region": "Feliz Natal-MT",
            "biome": str(r.get("biome", "Amazônia")),
            "inventory_date": iso,
            "extraction_reference_date": iso,
            "date_source": date_source,
            "date_precision": date_precision,
            "year": year,
            "lon": lon, "lat": lat,
            "geometry_wkt": Point(lon, lat).wkt,
            "geometry_type": "point",
            "geometry_source": "plot_centroid_utm_reconstructed",
            "geometry_available": False,
            "parcel_area_ha": 0.25,
            "agb_mg_ha": float(r["agb_mg_ha"]),
            "agb_uncertainty_mg_ha": np.nan,
            "uncertainty_type": "",
            "agb_rule": "ornl_modern_nested_chave2005_wsd (subplot 0.025 ha; palms/lians excluded)",
            "allometric_equation": str(c.get("allometric_equation", "Chave 2005 + WSD GWDD")),
            "biomass_definition": str(c.get("biomass_definition", "aboveground woody")),
            "location_accuracy_m": 25.0,
            "license": str(c.get("license", "NASA open data")),
            "citation": str(c.get("citation", "ORNL DAAC, doi:10.3334/ORNLDAAC/2007")),
            "quality_flags": (
                "plot_50x50m;nested_subplot_0.025ha;no_polygon_geometry;"
                "coords_kmz_validated_plot1_only;pre2017_frozen"
            ),
        })
    return pd.DataFrame(rows)
