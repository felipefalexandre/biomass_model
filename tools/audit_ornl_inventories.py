"""Auditoria dos inventarios ORNL SLB (2009-2018), uma linha por arquivo-ano.

Confere, sem calcular AGB final: layout, parcela/arvore, DBH, altura
(Htot/Hcom), especie, WSD, AGB/BA fornecidos, data, coordenadas, area
explicita, geometria (KMZ/shapefile) e cobertura por ano. Objetivo: separar
site-anos aptos a validacao recente (2017+) de fontes historicas/referencia
e listar bloqueios (area/altura/coordenada) antes de qualquer extracao.

Uso:
  python tools/audit_ornl_inventories.py \
    --data-dir data/raw/inventarios/ornl/bundle/extracted/Forest_Inventory_Brazil_2007/data \
    --coords data/reference/ornl_sites_coords.csv \
    --out data/processed/validation_base/ornl_inventory_audit.csv \
    --summary data/processed/validation_base/ornl_inventory_audit.json
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd


def _read(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="latin-1", low_memory=False)
    if len(frame.columns) == 1 and ";" in str(frame.columns[0]):
        frame = pd.read_csv(path, encoding="latin-1", sep=";", low_memory=False)
    frame.columns = [str(c).strip() for c in frame.columns]
    return frame


def _years_from_name(name: str) -> list[int]:
    return [int(y) for y in re.findall(r"(?:19|20)\d{2}", name)]


def _expand_year(token: str) -> int:
    year = int(token)
    return 2000 + year if year < 100 else year


def _find(pattern: str, columns: list[str]) -> str | None:
    rx = re.compile(pattern, re.I)
    for col in columns:
        if rx.match(col.strip()):
            return col
    return None


def _find_suffix(base_pattern: str, year: int, columns: list[str]) -> str | None:
    """Coluna com sufixo de ano (2015, .15, _15), ou generica sem sufixo."""
    y4 = str(year)
    y2 = f"{year % 100:02d}"
    rx = re.compile(rf"^{base_pattern}(?:[._]({y4}|{y2}))?$", re.I)
    generic = None
    for col in columns:
        m = rx.match(col.strip())
        if not m:
            continue
        suffix = m.group(1)
        if suffix is None:
            generic = col
        elif _expand_year(suffix) == year:
            return col
    return generic


def _kmz_stats(path: Path) -> dict:
    if not path.exists():
        return {"exists": False, "placemarks": 0, "polygons": 0}
    try:
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if n.lower().endswith(".kml")]
            if not names:
                return {"exists": True, "placemarks": 0, "polygons": 0}
            text = zf.read(names[0]).decode("utf-8", errors="replace")
        return {
            "exists": True,
            "placemarks": int(text.count("<Placemark")),
            "polygons": int(text.count("<Polygon")),
        }
    except Exception:
        return {"exists": True, "placemarks": 0, "polygons": 0}


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def audit_file(path: Path, coords_sites: set[str]) -> tuple[list[dict], list[str]]:
    frame = _read(path)
    cols = list(frame.columns)
    name_years = [y for y in _years_from_name(path.name) if 2000 <= y <= 2030]
    col_suffix_years: set[int] = set()
    for col in cols:
        m = re.search(r"[._](20\d{2}|\d{2})$", col)
        if m and re.search(r"^(DBH|Htot|Hcom|Dead|date|dates|WSD|DBH_)", col, re.I):
            year = _expand_year(m.group(1))
            if 2009 <= year <= 2018:
                col_suffix_years.add(year)
    years = sorted(set(name_years) | col_suffix_years)
    if not years:
        years = _years_from_name(path.name) or [pd.NA]
    match_site = re.match(r"^([A-Za-z]+_A\d+[a-z]?)_", path.name)
    site = match_site.group(1) if match_site else path.name.split("_")[0]
    stem = path.stem.replace("_Inventory", "").replace("_inventory", "")
    kmz = next(path.parent.glob(f"{stem}*inventory*.kmz"), None)
    if kmz is None:
        kmz = next(path.parent.glob(f"{site}*.kmz"), None)
    zips = list(path.parent.glob(f"{stem}*inventory*.zip"))
    readme = next(path.parent.parent.glob(f"comp/{stem}*.pdf"), None)
    if readme is None:
        readme = next(path.parent.parent.glob(f"comp/{site}*readme*.pdf"), None)
    species_col = next((c for c in cols if "scien" in c.lower()), None)
    type_col = _find(r"^type$", cols)
    area_col = next((c for c in cols if c.lower() in {"area", "area.code"}), None)
    plot_col = _find(r"^(plot|plot_ID|plot\.ID|plot\.p|group_code|transect)$", cols)
    if "group_code" in cols and "plot_ID" in cols:
        plot_col = "combo:group_code+plot_ID"
    east_col = next((c for c in cols if re.search(r"UTM[._ ]?Easting", c, re.I)), None)
    north_col = next((c for c in cols if re.search(r"UTM[._ ]?Northing", c, re.I)), None)
    lat_col = next((c for c in cols if re.search(r"^lat(itude)?$", c, re.I)), None)
    lon_col = next((c for c in cols if re.search(r"^lon(gitude)?$", c, re.I)), None)

    rows = []
    for year in years:
        y = int(year) if pd.notna(year) else None
        dbh_col = _find_suffix("DBH", y, cols) if y else _find(r"^DBH$", cols)
        if dbh_col is None and y and len(years) == 1:
            dbh_col = _find(r"^DBH", cols)
        htot_col = _find_suffix("Htot[c]?", y, cols) if y else None
        hcom_col = _find_suffix("Hcom", y, cols) if y else None
        dead_col = _find_suffix("Dead", y, cols) if y else None
        date_col = _find_suffix("date[s]?", y, cols) if y else None
        wsd_col = _find_suffix("WSD", y, cols) if y else None
        agb_col = _find_suffix("AGB", y, cols) if y else None
        ba_col = _find_suffix("BA", y, cols) if y else None
        area_sampled_col = _find_suffix("area_sampled", y, cols) if y else None

        dbh = _numeric(frame[dbh_col]) if dbh_col else pd.Series(np.nan, index=frame.index)
        htot = _numeric(frame[htot_col]) if htot_col else pd.Series(np.nan, index=frame.index)
        hcom = _numeric(frame[hcom_col]) if hcom_col else pd.Series(np.nan, index=frame.index)
        h_any = htot.where(htot.between(2, 70), hcom.where(hcom.between(2, 70)))
        ge10 = dbh >= 10
        n_ge10 = int(ge10.sum())
        h_cov = float(h_any[ge10].notna().mean()) if n_ge10 else float("nan")
        if dead_col:
            dead = frame[dead_col].astype(str).str.upper().isin({"TRUE", "1", "D", "YES"})
        else:
            dead = pd.Series(False, index=frame.index)
        if y and date_col:
            dates = frame[date_col].astype(str).str.replace(r"\.0$", "", regex=True)
            dates = dates[dates.str.match(r"^\d{8}$|^\d{4}-\d{2}-\d{2}")]
            date_min = dates.min() if len(dates) else None
            date_max = dates.max() if len(dates) else None
            n_dates = int(len(dates))
        else:
            date_min = date_max = None
            n_dates = 0
        if plot_col == "combo:group_code+plot_ID":
            n_plots = int(frame.groupby(["group_code", "plot_ID"]).ngroups)
        elif plot_col and plot_col in frame.columns:
            n_plots = int(frame[plot_col].nunique(dropna=True))
        else:
            n_plots = 0
        area_values = frame[area_col].astype(str).unique().tolist()[:3] if area_col else []
        area_numeric = False
        if area_col:
            nums = pd.to_numeric(frame[area_col], errors="coerce")
            area_numeric = bool(nums.notna().any())
        coords = {}
        if east_col and north_col:
            east = _numeric(frame[east_col])
            north = _numeric(frame[north_col])
            coords = {
                "easting": east_col, "northing": north_col,
                "n_east": int(east.notna().sum()), "n_north": int(north.notna().sum()),
                "east_range": [float(east.min()), float(east.max())]
                if east.notna().any() else [],
                "north_range": [float(north.min()), float(north.max())]
                if north.notna().any() else [],
            }
            if (east.notna().any() and north.notna().any()
                    and east.abs().max() <= 180 and north.abs().max() <= 90):
                coords["looks_like_lonlat"] = True
        elif lat_col and lon_col:
            coords = {"lat": lat_col, "lon": lon_col,
                      "n_east": int(_numeric(frame[lon_col]).notna().sum()),
                      "n_north": int(_numeric(frame[lat_col]).notna().sum())}

        kmz_info = _kmz_stats(kmz) if kmz else {"exists": False, "placemarks": 0, "polygons": 0}
        flags = []
        if y is not None and y < 2017:
            flags.append("pre_2017")
        if y is not None and y >= 2017:
            flags.append("recent_2017plus")
        if dbh_col is None:
            flags.append("no_dbh_column")
        if not n_ge10:
            flags.append("no_dbh_ge10")
        if h_any[ge10].notna().sum() == 0:
            flags.append("no_height")
        elif h_cov < 0.5:
            flags.append("height_coverage_lt50")
        if dead_col is None:
            flags.append("no_dead_column")
        if species_col is None:
            flags.append("no_species")
        if wsd_col is None:
            flags.append("no_wsd_column")
        if agb_col is None:
            flags.append("no_agb_column")
        if area_sampled_col is None:
            flags.append("no_explicit_area")
        if not (east_col and north_col):
            flags.append("no_utm_columns")
        elif coords.get("n_east", 0) == 0:
            flags.append("no_utms_values")
        if coords.get("looks_like_lonlat"):
            flags.append("coords_look_lonlat")
        if not kmz_info["exists"]:
            flags.append("no_kmz")
        if not zips:
            flags.append("no_plot_shp")
        if site not in coords_sites:
            flags.append("no_site_in_coords_table")

        rows.append({
            "file": path.name, "site": site, "year": y,
            "n_rows": int(len(frame)), "n_plots": n_plots,
            "dbh_col": dbh_col or "", "h_tot_col": htot_col or "",
            "h_com_col": hcom_col or "", "dead_col": dead_col or "",
            "species_col": species_col or "", "wsd_col": wsd_col or "",
            "agb_col": agb_col or "", "ba_col": ba_col or "",
            "area_sampled_col": area_sampled_col or "",
            "date_col": date_col or "",
            "n_dbh": int(dbh.notna().sum()), "n_dbh_ge10": n_ge10,
            "n_h_tot": int(htot.between(2, 70).sum()),
            "n_h_com": int(hcom.between(2, 70).sum()),
            "h_coverage_ge10": h_cov,
            "n_dead": int(dead.sum()),
            "n_species": int(frame[species_col].notna().sum()) if species_col else 0,
            "n_wsd": int(_numeric(frame[wsd_col]).notna().sum()) if wsd_col else 0,
            "n_agb": int((_numeric(frame[agb_col]) > 0).sum()) if agb_col else 0,
            "n_ba": int(_numeric(frame[ba_col]).notna().sum()) if ba_col else 0,
            "n_dates": n_dates, "date_min": date_min, "date_max": date_max,
            "area_column_values": "|".join(map(str, area_values)),
            "area_numeric": area_numeric,
            "has_kmz": bool(kmz_info["exists"]),
            "kmz_placemarks": kmz_info["placemarks"],
            "kmz_polygons": kmz_info["polygons"],
            "has_plot_shp_zip": bool(zips),
            "has_readme_pdf": bool(readme),
            "has_site_coords": site in coords_sites,
            "coords": json.dumps(coords, ensure_ascii=False),
            "flags": ";".join(flags),
        })
    return rows, cols


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--coords", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary", required=True)
    args = ap.parse_args()
    coords = pd.read_csv(args.coords)
    coords_sites = set(coords["site"].astype(str))
    rows = []
    files = sorted(Path(args.data_dir).glob("*nventory*.csv"))
    for path in files:
        file_rows, _ = audit_file(path, coords_sites)
        rows.extend(file_rows)
    table = pd.DataFrame(rows)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False, encoding="utf-8")
    recent = table[table["year"] >= 2017] if len(table) else table
    summary = {
        "files": int(len(files)),
        "site_years": int(len(table)),
        "years": sorted(int(y) for y in table["year"].dropna().unique()),
        "recent_2017plus_site_years": int(len(recent)),
        "recent_2017plus_with_height_ge50pct": int(
            (recent["h_coverage_ge10"] >= 0.5).sum()) if len(recent) else 0,
        "recent_2017plus_with_explicit_area": int(
            (recent["area_sampled_col"] != "").sum()) if len(recent) else 0,
        "files_with_explicit_area_sampled": int(
            table.loc[table["area_sampled_col"] != "", "file"].nunique()),
        "files_with_agb_column": int(
            table.loc[table["agb_col"] != "", "file"].nunique()),
        "files_with_wsd_column": int(
            table.loc[table["wsd_col"] != "", "file"].nunique()),
        "files_with_kmz": int(table.loc[table["has_kmz"], "file"].nunique()),
        "files_with_coords_anomaly": sorted(
            table.loc[table["flags"].str.contains("coords_look_lonlat"),
                      "file"].unique().tolist()),
        "out": str(out),
    }
    Path(args.summary).write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
