"""GEDI L2A/L2B: busca (CMR), download e extracao de metricas estruturais.

L2A: alturas relativas (`rh98`, `rh95`, `rh90`, `rh100`) e `cover` quando presente.
L2B: `cover`, `pai`, `fhd_normal`, `rh100`.
Le HDF5 com o driver HDF5 do GDAL (rasterio), sem h5py. A geolocalizacao fica em
``BEAMxxxx/geolocation/...`` e os flags de qualidade variam por produto.

Uso tipico:
    fetch_gedi_l2(bbox, "2019-01-01", "2023-12-31", out_csv,
                  work_dir, product="L2B", smallest=True, max_granules=1)
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from rasterio.errors import NotGeoreferencedWarning

warnings.filterwarnings("ignore", category=NotGeoreferencedWarning)

from ..credentials import require_earthdata
from ..manifest import build_manifest, write_manifest

SHORT_NAME = {"L2A": "GEDI02_A", "L2B": "GEDI02_B"}
BEAMS = ["BEAM0000", "BEAM0001", "BEAM0010", "BEAM0011",
         "BEAM0101", "BEAM0110", "BEAM1000", "BEAM1011"]

#: caminho relativo ao grupo BEAMxxxx de cada variavel
VAR_PATHS = {
    "L2A": {
        "lat_lowestmode": "lat_lowestmode",
        "lon_lowestmode": "lon_lowestmode",
        "elev_lowestmode": "elev_lowestmode",
        "quality_flag": "quality_flag",
        "degrade_flag": "degrade_flag",
        "sensitivity": "sensitivity",
        "solar_elevation": "solar_elevation",
        "shot_number": "shot_number",
        "beam": "beam",
    },
    "L2B": {
        "cover": "cover", "pai": "pai", "fhd_normal": "fhd_normal", "rh100": "rh100",
        "lat_lowestmode": "geolocation/lat_lowestmode",
        "lon_lowestmode": "geolocation/lon_lowestmode",
        "elev_lowestmode": "geolocation/elev_lowestmode",
        "degrade_flag": "geolocation/degrade_flag",
        "sensitivity": "sensitivity",
        "solar_elevation": "geolocation/solar_elevation",
        "surface_flag": "surface_flag",
        "shot_number": "shot_number",
        "beam": "beam",
    },
}
VARS = {product: list(paths) for product, paths in VAR_PATHS.items()}

LICENSE = "NASA (aberto, atribuicao)"
ACCOUNT = "Earthdata Login + token + app LP DAAC autorizada"
SOURCE = {
    "L2A": "https://doi.org/10.5067/GEDI/GEDI02_A.002",
    "L2B": "https://doi.org/10.5067/GEDI/GEDI02_B.002",
}


def _read_var(path: str | Path, beam: str, rel: str) -> np.ndarray:
    uri = 'HDF5:"{}"://{}/{}'.format(Path(path).as_posix(), beam, rel)
    with rasterio.open(uri) as ds:
        return ds.read(1).ravel()


def _read_rh_percentiles(path: str | Path, beam: str,
                         percentiles: tuple[int, ...] = (10, 25, 50, 75, 90, 95, 98, 100),
                         ) -> dict[str, np.ndarray]:
    """Le a matriz ``rh`` (n_shots, 101) do L2A e extrai colunas de percentil."""
    uri = 'HDF5:"{}"://{}/rh'.format(Path(path).as_posix(), beam)
    with rasterio.open(uri) as ds:
        matrix = ds.read(1)  # (n_shots, 101)
    out: dict[str, np.ndarray] = {}
    for pct in percentiles:
        if pct < matrix.shape[1]:
            out[f"rh{pct}"] = matrix[:, pct].astype("float32")
    return out


def extract_granule_l2(path: str | Path, bbox: tuple[float, float, float, float],
                       product: str = "L2B", min_sensitivity: float = 0.5,
                       quality_only: bool = True) -> dict[str, np.ndarray]:
    """Le um granulo L2A/L2B e devolve arrays filtrados dentro do bbox.

    Variaveis ausentes no produto sao ignoradas. Filtro: ``quality_flag == 1`` (se houver),
    ``surface_flag == 1`` (terra, se houver) e ``sensitivity >= min_sensitivity``.
    """
    if product not in VAR_PATHS:
        raise ValueError(f"produto invalido: {product}")
    west, south, east, north = bbox
    paths = VAR_PATHS[product]
    arrays: dict[str, list[np.ndarray]] = {}
    for beam in BEAMS:
        cols: dict[str, np.ndarray] = {}
        for var, rel in paths.items():
            try:
                cols[var] = _read_var(path, beam, rel)
            except Exception:
                continue
        if product == "L2A":
            try:
                cols.update(_read_rh_percentiles(path, beam))
            except Exception:
                pass
        if "lat_lowestmode" not in cols or "lon_lowestmode" not in cols:
            continue
        n = len(cols["lat_lowestmode"])
        for var, values in cols.items():
            if len(values) != n:
                continue
            arrays.setdefault(var, []).append(values)
    if not arrays:
        raise RuntimeError(f"nenhuma variavel legivel em {path}")

    data = {var: np.concatenate(values) for var, values in arrays.items()}
    inside = (
        (data["lon_lowestmode"] >= west) & (data["lon_lowestmode"] <= east)
        & (data["lat_lowestmode"] >= south) & (data["lat_lowestmode"] <= north)
    )
    keep = inside.copy()
    if quality_only:
        q = data.get("quality_flag")
        if q is not None:
            keep &= (q == 1)
        surface = data.get("surface_flag")
        if surface is not None:
            keep &= (surface == 1)
    sens = data.get("sensitivity")
    if sens is not None:
        keep &= np.isfinite(sens) & (sens >= min_sensitivity)
    out = {var: values[keep] for var, values in data.items()}
    out["granule"] = np.array([Path(path).stem] * int(keep.sum()))
    return out


def extract_file_to_csv(path: str | Path, bbox: tuple[float, float, float, float],
                        out_csv: str | Path, product: str = "L2B",
                        min_sensitivity: float = 0.5, quality_only: bool = True) -> dict[str, Any]:
    """Extrai um granulo ja baixado para CSV (util quando o download ja existe)."""
    data = extract_granule_l2(path, bbox, product=product,
                              min_sensitivity=min_sensitivity, quality_only=quality_only)
    table = pd.DataFrame(data)
    if "degrade_flag" in table:
        table["degrade_zero"] = table["degrade_flag"] == 0
    out = Path(out_csv)
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False)
    return {"product": product, "rows": int(len(table)), "path": str(out),
            "granule": Path(path).stem}


def fetch_gedi_l2(bbox: tuple[float, float, float, float], start: str, end: str,
                  out_csv: str | Path, work_dir: str | Path, product: str = "L2B",
                  version: str = "002", max_granules: int | None = 1,
                  smallest: bool = True, min_sensitivity: float = 0.5,
                  quality_only: bool = True, manifest: bool = True) -> dict[str, Any]:
    import earthaccess

    require_earthdata()
    earthaccess.login(strategy="environment")
    granules = earthaccess.search_data(
        short_name=SHORT_NAME[product], version=version,
        bounding_box=bbox, temporal=(start, end), count=-1,
    )
    if not granules:
        raise RuntimeError(f"nenhum granulo {product} encontrado")
    if smallest:
        granules = sorted(granules, key=lambda g: float(getattr(g, "size", 1e18)))
    if max_granules is not None:
        granules = granules[:max_granules]

    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    files = earthaccess.download(granules, str(work))

    frames = []
    for file in files:
        try:
            data = extract_granule_l2(file, bbox, product=product,
                                      min_sensitivity=min_sensitivity,
                                      quality_only=quality_only)
        except Exception as exc:
            print(f"aviso: {Path(file).name}: {exc}")
            continue
        frame = pd.DataFrame({k: v for k, v in data.items()})
        if not frame.empty:
            frames.append(frame)
    if not frames:
        raise RuntimeError("nenhum footprint valido apos o filtro de qualidade")

    table = pd.concat(frames, ignore_index=True)
    if "degrade_flag" in table:
        table["degrade_zero"] = table["degrade_flag"] == 0
    table = table.sort_values("shot_number").reset_index(drop=True)

    out_path = Path(out_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_path, index=False)

    summary = {
        "product": product, "rows": int(len(table)),
        "granules_downloaded": len(files),
        "granules_used": int(table["granule"].nunique()),
        "path": str(out_path),
    }
    for col in ("cover", "rh98", "pai", "fhd_normal"):
        if col in table:
            summary[f"{col}_median"] = float(table[col].median())
    if manifest:
        write_manifest(
            build_manifest(
                f"gedi_{product.lower()}",
                {"bbox": bbox, "start": start, "end": end, "version": version,
                 "max_granules": max_granules, "smallest": smallest,
                 "min_sensitivity": min_sensitivity, **summary},
                [out_path], license=LICENSE, account=ACCOUNT,
                source=SOURCE[product],
                notes="HDF5 lido no diretorio de trabalho; metricas estruturais por footprint",
            )
        )
    return summary
