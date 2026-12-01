"""Monta candidatos de validação externa a partir dos inventários modernos ORNL.

Desenho oficial (Tabela 1 de ``comp/Forest_Inventory_Brazil.pdf``; docs/76):

- **FN_A01 2015**: parcela 50x50 m (0,25 ha) para DBH >= 35 cm e **subparcela 5x50 m
  (0,025 ha)** para DBH >= 10 cm. O readme diz "2 x 50m" (erro); a densidade de 10-35 cm a
  0,025 ha fica em ~440 fustes/ha, coerente. O UTM vem com separador de milhar
  (ex.: ``70.661.811.988.124``): parte inteira de 6 digitos (E) e 7 (N). Coordenadas so
  validadas na parcela 1 (unico poligono do KMZ).
- **PAR_A01 2018**: parcela 50x50 m e subparcela 20x50 m (0,10 ha), mas apenas ~14% das
  arvores com DBH >= 10 cm tem altura; AGB por Chave 3-var nao e calculavel sem imputacao.

As linhas de sítio com bloqueio saem com ``fit_for_use="excluded"``; o resumo JSON mantém a
sensibilidade da AGBD à área da subparcela.

Uso:
  python tools/build_ornl_modern_validation.py \
    --data-dir .../Forest_Inventory_Brazil_2007/data \
    --coords data/reference/ornl_sites_coords.csv \
    --out data/processed/validation_base/ornl_modern_plots.csv
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point

from biomass_model.allometry import liana_agb, palm_agb
from biomass_model.allometry.wood_density import enrich, load_wood_density
from biomass_model.inventory.schema import normalize_observations

#: Area da subparcela oficial (Tabela 1 do pacote ORNL) e limiar de DBH da parcela grande (cm).
SITE_CONFIG = {
    "FN_A01_2015_Inventory.csv": dict(
        site="FN_A01", year=2015, documented_subplot_ha=0.025,  # 5 x 50m (Tabela 1)
        dbh_big_cm=35.0,
        note="parcela 0,25 ha (>=35cm) + subparcela 5x50m=0,025 ha (>=10cm); readme '2x50' e erro",
    ),
    "PAR_A01_2018_Inventory.csv": dict(
        site="PAR_A01", year=2018, documented_subplot_ha=0.10,  # 20 x 50m
        dbh_big_cm=35.0,
        note="readme 20x50m; altura ausente em ~86% das arvores",
    ),
}

#: Areas plausiveis para a analise de sensibilidade (ha).
SENSITIVITY_AREAS = (0.01, 0.025, 0.10, 0.25)


def _read(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="latin-1", low_memory=False)
    if len(frame.columns) == 1 and ";" in str(frame.columns[0]):
        frame = pd.read_csv(path, encoding="latin-1", sep=";", low_memory=False)
    return frame


def _parse_coord(series: pd.Series, int_width: int) -> pd.Series:
    """Reconstroi UTM cujo separador de milhar virou ponto.

    A parte inteira tem largura fixa (E=6, N=7 digitos nas zonas/hemisferio usados); o resto
    e fracao. Funciona tanto para ``70.661.811.988.124`` (milhar) quanto para ``220542.4303``
    (decimal). Valores limpos e inteiros sao aceitos.
    """
    def one(value: object) -> float:
        text = str(value).strip().replace(".", "")
        if not text or text.lower() in {"nan", "na"}:
            return float("nan")
        sign = ""
        if text[0] in "+-":
            sign, text = text[0], text[1:]
        if not text.isdigit():
            return float("nan")
        if len(text) <= int_width:
            return float(sign + text)
        return float(sign + text[:int_width] + "." + text[int_width:])

    return series.map(one).astype("float64")


def _kmz_centroids(kmz_path: Path) -> dict[str, tuple[float, float]]:
    """Retorna {nome_da_parcela: (lon, lat)} a partir de um KMZ (KML)."""
    if not kmz_path.exists():
        return {}
    with zipfile.ZipFile(kmz_path) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".kml")]
        if not names:
            return {}
        text = zf.read(names[0]).decode("utf-8", errors="replace")
    out: dict[str, tuple[float, float]] = {}
    for mark in re.findall(r"<Placemark[^>]*>(.*?)</Placemark>", text, re.S):
        name_match = re.search(r"<name>(.*?)</name>", mark, re.S)
        coords = re.search(r"<coordinates>(.*?)</coordinates>", mark, re.S)
        if not name_match or not coords:
            continue
        pts = [c for c in coords.group(1).split() if c.strip()]
        lons, lats = [], []
        for pt in pts:
            parts = pt.split(",")
            lons.append(float(parts[0]))
            lats.append(float(parts[1]))
        if lons:
            out[name_match.group(1).strip()] = (sum(lons) / len(lons), sum(lats) / len(lats))
    return out


def _prepare(path: Path, cfg: dict, wood: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Limpa arvores, calcula AGB por fuste e devolve estatisticas de suporte."""
    d = _read(path)
    d = d.rename(columns={c: str(c).strip() for c in d.columns})
    species_col = next(c for c in d.columns if "scien" in str(c).lower())
    d = enrich(d, species_col=species_col, table=wood)
    d["dap"] = pd.to_numeric(d["DBH"], errors="coerce")
    htot = pd.to_numeric(d.get("Htot"), errors="coerce")
    hcom = pd.to_numeric(d.get("Hcom"), errors="coerce")
    d["h"] = htot.where(htot.between(2, 70), hcom.where(hcom.between(2, 70)))
    d["h_source"] = np.where(htot.between(2, 70), "Htot",
                             np.where(hcom.between(2, 70), "Hcom", "none"))
    d["type_up"] = d["type"].astype(str).str.strip().str.upper()
    if "Dead" in d.columns:
        d["is_dead"] = d["Dead"].astype(str).str.upper().isin({"D", "TRUE", "1"})
    else:
        d["is_dead"] = False
    d = d[d["dap"].ge(10)].copy()

    stats = {
        "n_dbh_ge10": int(len(d)),
        "h_coverage": float(d["h"].notna().mean()) if len(d) else float("nan"),
        "h_from_hcom_share": float((d["h_source"] == "Hcom").mean()) if len(d) else float("nan"),
        "n_dead": int(d["is_dead"].sum()),
        "n_palm_liana": int(d["type_up"].isin({"P", "PT", "L"}).sum()),
        "n_no_height": int(d["h"].isna().sum()),
    }
    # remove mortas e sem altura; palmeiras/lianas ficam marcadas e sao excluidas do AGB
    d = d[~d["is_dead"] & d["h"].notna()].copy()
    d["is_pl"] = d["type_up"].isin({"P", "PT", "L"})

    def agb_row(row: pd.Series) -> float:
        if row["is_pl"]:
            return np.nan
        return float(0.0509 * float(row["wd_g_cm3"]) * row["dap"] ** 2 * row["h"] / 1000.0)

    d["agb_mg"] = d.apply(agb_row, axis=1)
    stats["n_used_trees"] = int(d["agb_mg"].notna().sum())
    return d, stats


def _raw_plot_centroids(path: Path, lon0: float, lat0: float) -> pd.DataFrame:
    """Centroide por parcela usando TODAS as arvores (inclusive mortas), p/ validar o UTM."""
    d = _read(path)
    d = d.rename(columns={c: str(c).strip() for c in d.columns})
    zone = int((lon0 + 180.0) // 6.0) + 1
    transformer = Transformer.from_crs(f"EPSG:327{zone:02d}", "EPSG:4326", always_xy=True)
    d["east"] = _parse_coord(d["UTM.Easting"], 6)
    d["north"] = _parse_coord(d["UTM.Northing"], 7)
    rows = []
    for plot, group in d.groupby("plot"):
        e = group["east"].dropna()
        n = group["north"].dropna()
        if not len(e) or not len(n):
            continue
        lon, lat = transformer.transform(float(e.mean()), float(n.mean()))
        rows.append({"plot": plot, "lon": lon, "lat": lat,
                     "east": float(e.mean()), "north": float(n.mean())})
    return pd.DataFrame(rows)


def _coordinate_validation(path: Path, cfg: dict, lon0: float, lat0: float,
                           kmz: dict[str, tuple[float, float]]) -> dict:
    table = _raw_plot_centroids(path, lon0, lat0)
    errors = {}
    for _, row in table.iterrows():
        key = str(row["plot"]).replace(".0", "")
        if key in kmz:
            klon, klat = kmz[key]
            dy = (row["lat"] - klat) * 111_320.0
            dx = (row["lon"] - klon) * 111_320.0 * np.cos(np.radians(klat))
            errors[key] = round(float(np.hypot(dx, dy)), 2)
    return {
        "n_plots_with_coords": int(len(table)),
        "lon_min": float(table["lon"].min()), "lon_max": float(table["lon"].max()),
        "lat_min": float(table["lat"].min()), "lat_max": float(table["lat"].max()),
        "kmz_errors_m": errors,
        "kmz_note": "KMZ so tem a parcela 1; demais coordenadas vem da reconstrucao UTM",
    }


def _plot_table(d: pd.DataFrame, cfg: dict, lon0: float, lat0: float) -> pd.DataFrame:
    zone = int((lon0 + 180.0) // 6.0) + 1
    transformer = Transformer.from_crs(f"EPSG:327{zone:02d}", "EPSG:4326", always_xy=True)
    subplot = cfg["documented_subplot_ha"]
    thr = cfg["dbh_big_cm"]
    rows = []
    for plot, group in d.groupby("plot"):
        trees = group[group["agb_mg"].notna()].copy()
        if not len(trees):
            continue
        trees["big"] = trees["dap"] >= thr
        e_series = _parse_coord(group["UTM.Easting"], 6) if "UTM.Easting" in group else None
        n_series = _parse_coord(group["UTM.Northing"], 7) if "UTM.Northing" in group else None
        e_ok = e_series.dropna() if e_series is not None else pd.Series(dtype=float)
        n_ok = n_series.dropna() if n_series is not None else pd.Series(dtype=float)
        if len(e_ok) and len(n_ok):
            east, north = float(e_ok.mean()), float(n_ok.mean())
            lon, lat = transformer.transform(east, north)
        else:
            east = north = lon = lat = float("nan")
        agb_big = float(trees.loc[trees["big"], "agb_mg"].sum())
        agb_small = float(trees.loc[~trees["big"], "agb_mg"].sum())
        rows.append({
            "plot": plot,
            "n_big": int(trees["big"].sum()),
            "n_small": int((~trees["big"]).sum()),
            "agb_big": agb_big,
            "agb_small": agb_small,
            "agbd_documented": agb_big / 0.25 + agb_small / subplot,
            "agbd_naive": (agb_big + agb_small) / 0.25,
            "east": east,
            "north": north,
            "lon": lon,
            "lat": lat,
            "h_from_hcom_share": float((trees["h_source"] == "Hcom").mean()),
            "wd_species_share": float((trees["wd_rank"] == "species").mean()),
        })
    return pd.DataFrame(rows)


def _sensitivity(d: pd.DataFrame, cfg: dict) -> list[dict]:
    thr = cfg["dbh_big_cm"]
    trees = d[d["agb_mg"].notna()].copy()
    trees["big"] = trees["dap"] >= thr
    per_plot_big = trees[trees["big"]].groupby("plot")["agb_mg"].sum()
    per_plot_small = trees[~trees["big"]].groupby("plot")["agb_mg"].sum()
    out = []
    for area in SENSITIVITY_AREAS:
        agbd = per_plot_big / 0.25 + per_plot_small / area
        out.append({
            "subplot_ha": area,
            "p10": float(agbd.quantile(0.10)),
            "p50": float(agbd.median()),
            "mean": float(agbd.mean()),
            "max": float(agbd.max()),
        })
    return out


def build_site(path: Path, cfg: dict, coords: pd.DataFrame, wood: pd.DataFrame,
               kmz_dir: Path) -> tuple[pd.DataFrame, dict]:
    d, stats = _prepare(path, cfg, wood)
    lon0 = float(coords.loc[cfg["site"], "lon"])
    lat0 = float(coords.loc[cfg["site"], "lat"])
    kmz_path = kmz_dir / f"{cfg['site']}_{cfg['year']}_inventory_plots.kmz"
    kmz = _kmz_centroids(kmz_path)
    table = _plot_table(d, cfg, lon0, lat0)

    excluded = []
    caveats = []
    if stats["h_coverage"] < 0.90:
        excluded.append(f"altura disponivel em apenas {100 * stats['h_coverage']:.0f}% das arvores")
    if table.empty:
        excluded.append("sem parcelas utilizaveis")
    if cfg["site"] == "FN_A01":
        caveats.append("readme dizia 2x50m; desenho oficial 5x50m (Tabela 1) confirmado pela densidade")
        caveats.append("coordenadas validadas por KMZ so na parcela 1; demais por reconstrucao UTM")
    usable = len(excluded) == 0
    role = "validation" if usable else "excluded"

    obs = []
    for _, row in table.iterrows():
        pid = str(row["plot"]).replace(".0", "")
        obs.append({
            "observation_id": f"ornl_modern:{cfg['site']}:{pid}",
            "site": f"{cfg['site']}_{pid}",
            "source": "ORNL_MODERN",
            "source_version": f"{cfg['site']}_{cfg['year']}",
            "observation_type": "field",
            "reference_date": f"{cfg['year']}-01-01",
            "geometry_wkt": Point(row["lon"], row["lat"]).wkt if np.isfinite(row["lon"]) else "",
            "crs": "EPSG:4326",
            "lon": row["lon"],
            "lat": row["lat"],
            "location_accuracy_m": 25.0,
            "support_area_ha": 0.25,
            "biome": "",
            "fitofisionomia": "",
            "fitofisionomia_group": "",
            "mapbiomas_class": np.nan,
            # AGBD aninhada com a area oficial da subparcela (5x50m = 0,025 ha no FN).
            "agb_mg_ha": float(row["agbd_documented"]),
            "agb_uncertainty_mg_ha": np.nan,
            "uncertainty_type": "",
            "uncertainty_components": "wsd=GWDD;height=Htot/Hcom",
            "biomass_definition": "aboveground woody, trees DBH>=10cm; palms/lians excluded",
            "method": "ornl_modern_nested_chave2005_wsd",
            "allometric_equation": "Chave 2005 (3-var) + WSD GWDD; palms/lians excluded",
            "quality_flags": (
                f"n_big={row['n_big']};n_small={row['n_small']};"
                f"subplot_ha={cfg['documented_subplot_ha']};"
                f"h_from_hcom_share={row['h_from_hcom_share']:.2f};"
                f"wd_species_share={row['wd_species_share']:.2f};"
                f"agbd_naive={row['agbd_naive']:.1f};"
                f"agbd_nested_documented={row['agbd_documented']:.1f};"
                f"excluded_reasons={'|'.join(excluded)};"
                f"caveats={'|'.join(caveats)}"
            ),
            "license": "NASA open data",
            "citation": "ORNL DAAC, doi:10.3334/ORNLDAAC/2007",
            "model_status": role,
            "independent": "true",
            "evidence_tier": "T2",
            "fit_for_use": role,
            "support_type": "plot",
            "spatial_use": "point",
            "notes": f"site={cfg['site']};year={cfg['year']};{cfg['note']}",
        })

    summary = {
        "site": cfg["site"],
        "year": cfg["year"],
        "file": path.name,
        "documented_subplot_ha": cfg["documented_subplot_ha"],
        "dbh_big_cm": cfg["dbh_big_cm"],
        "n_plots": int(len(table)),
        "support_stats": stats,
        "sensitivity": _sensitivity(d, cfg),
        "coordinate_validation": _coordinate_validation(path, cfg, lon0, lat0, kmz),
        "excluded_reasons": excluded,
        "caveats": caveats,
        "usable_for_validation": usable,
    }
    return normalize_observations(pd.DataFrame(obs)), summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--coords", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--kmz-dir", default=None,
                    help="diretorio com os *_inventory_plots.kmz (default: data-dir)")
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    kmz_dir = Path(args.kmz_dir) if args.kmz_dir else data_dir
    coords = pd.read_csv(args.coords).set_index("site")
    wood = load_wood_density()

    frames, summaries = [], []
    for filename, cfg in SITE_CONFIG.items():
        path = data_dir / filename
        if not path.exists():
            summaries.append({"site": cfg["site"], "status": f"arquivo ausente: {filename}"})
            continue
        frame, summary = build_site(path, cfg, coords, wood, kmz_dir)
        frames.append(frame)
        summaries.append(summary)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    table = pd.concat(frames, ignore_index=True) if frames else normalize_observations(pd.DataFrame())
    table.to_csv(out, index=False, encoding="utf-8")
    report = {"plots": int(len(table)), "sites": summaries, "out": str(out)}
    out.with_suffix(".summary.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
