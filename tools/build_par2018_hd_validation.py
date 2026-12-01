"""Segundo sitio externo independente: PAR_A01 2018 com altura H-D explicita.

O PAR_A01 2018 nao tem altura medida para ~86% das arvores. Para permitir uma validacao
externa de sensibilidade (nunca silenciosa), ajusta-se uma relacao altura-diametro no
PAR_A01 2013 (transectos, 687 pares DBH-H) e aplica-se aos DAP de 2018. Cada parcela e
marcada com `height_source=HD_PAR2013` e a fracao de altura medida.

Desenho (Tabela 1 oficial): parcela 50x50 m (0,25 ha) para DBH >= 35 cm; subparcela
20x50 m (0,10 ha) para DBH >= 10 cm. Palmeiras/lianas excluidas. Saida no esquema canonico.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point

from biomass_model.allometry.wood_density import enrich, load_wood_density
from biomass_model.inventory.schema import normalize_observations

SITE = "PAR_A01"
YEAR = 2018
SUBPLOT_HA = 0.10
DBH_BIG_CM = 35.0


def _read(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path, encoding="latin-1", low_memory=False)
    if len(d.columns) == 1 and ";" in str(d.columns[0]):
        d = pd.read_csv(path, encoding="latin-1", sep=";", low_memory=False)
    d.columns = [str(c).strip() for c in d.columns]
    return d


def _parse_coord(series: pd.Series, int_width: int) -> pd.Series:
    def one(v: object) -> float:
        s = str(v).strip().replace(".", "")
        if not s or s.lower() in {"nan", "na"} or not s.isdigit():
            return float("nan")
        return float(s) if len(s) <= int_width else float(s[:int_width] + "." + s[int_width:])
    return series.map(one).astype("float64")


def fit_height_diameter(path: Path) -> dict:
    d = _read(path)
    dbh = pd.to_numeric(d["DBH.2013"], errors="coerce")
    h = pd.to_numeric(d["Htot.2013"], errors="coerce")
    ok = (dbh >= 10) & h.between(2, 70)
    x, y = dbh[ok].to_numpy(float), h[ok].to_numpy(float)
    b, a = np.polyfit(np.log(x), np.log(y), 1)
    pred = np.exp(a + b * np.log(x))
    r2 = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
    return {
        "a": float(np.exp(a)), "b": float(b), "n": int(len(x)), "r2": float(r2),
        "rmse_m": float(np.sqrt(np.mean((y - pred) ** 2))),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--coords", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    data = Path(args.data_dir)
    hd = fit_height_diameter(data / "PAR_A01_2013_2018_Inventory.csv")

    d = _read(data / "PAR_A01_2018_Inventory.csv")
    species = next(c for c in d.columns if "scien" in str(c).lower())
    d = enrich(d, species_col=species, table=load_wood_density())
    d["dap"] = pd.to_numeric(d["DBH"], errors="coerce")
    d["h_obs"] = pd.to_numeric(d.get("Htot"), errors="coerce")
    d["h_hd"] = hd["a"] * d["dap"].where(d["dap"] > 0) ** hd["b"]
    d["h"] = d["h_obs"].where(d["h_obs"].between(2, 70), d["h_hd"])
    d["h_src"] = np.where(d["h_obs"].between(2, 70), "measured", "HD_PAR2013")
    d["type_up"] = d["type"].astype(str).str.strip().str.upper()
    if "Dead" in d.columns:
        d = d[~d["Dead"].astype(str).str.upper().isin({"D", "TRUE", "1"})]
    d = d[(d["dap"] >= 10) & d["h"].notna()].copy()

    def agb(r: pd.Series) -> float:
        if r["type_up"] in {"P", "PT", "L"}:
            return np.nan
        return float(0.0509 * float(r["wd_g_cm3"]) * r["dap"] ** 2 * r["h"] / 1000.0)

    d["agb"] = d.apply(agb, axis=1)
    d["big"] = d["dap"] >= DBH_BIG_CM

    coords = pd.read_csv(args.coords).set_index("site")
    lon0 = float(coords.loc[SITE, "lon"])
    zone = int((lon0 + 180.0) // 6.0) + 1
    transformer = Transformer.from_crs(f"EPSG:327{zone:02d}", "EPSG:4326", always_xy=True)

    rows = []
    for plot, g in d.groupby("plot"):
        trees = g[g["agb"].notna()]
        if not len(trees):
            continue
        e = _parse_coord(g["UTM.Easting"], 6).dropna()
        n = _parse_coord(g["UTM.Northing"], 7).dropna()
        lon, lat = transformer.transform(float(e.mean()), float(n.mean()))
        agb_big = float(trees.loc[trees["big"], "agb"].sum())
        agb_small = float(trees.loc[~trees["big"], "agb"].sum())
        agbd = agb_big / 0.25 + agb_small / SUBPLOT_HA
        pid = str(plot).replace(".0", "")
        rows.append({
            "observation_id": f"ornl_modern:{SITE}:{pid}",
            "site": f"{SITE}_{pid}",
            "source": "ORNL_MODERN",
            "source_version": f"{SITE}_{YEAR}",
            "observation_type": "field",
            "reference_date": f"{YEAR}-01-01",
            "geometry_wkt": Point(lon, lat).wkt,
            "crs": "EPSG:4326",
            "lon": lon, "lat": lat,
            "location_accuracy_m": 25.0,
            "support_area_ha": 0.25,
            "biome": "Amazônia",
            "fitofisionomia": "",
            "fitofisionomia_group": "forest",
            "mapbiomas_class": np.nan,
            "agb_mg_ha": agbd,
            "agb_uncertainty_mg_ha": np.nan,
            "uncertainty_type": "",
            "uncertainty_components": "wsd=GWDD;height=measured|HD_PAR2013",
            "biomass_definition": "aboveground woody, trees DBH>=10cm; palms/lians excluded",
            "method": "ornl_modern_nested_chave2005_wsd_hd_par2013",
            "allometric_equation": "Chave 2005 (3-var) + WSD GWDD; H-D PAR2013",
            "quality_flags": (
                f"n_big={int(trees['big'].sum())};n_small={int((~trees['big']).sum())};"
                f"h_measured_share={(trees['h_src'] == 'measured').mean():.2f};"
                f"hd_a={hd['a']:.3f};hd_b={hd['b']:.3f};hd_r2={hd['r2']:.3f}"
            ),
            "license": "NASA open data",
            "citation": "ORNL DAAC, doi:10.3334/ORNLDAAC/2007",
            "model_status": "validation",
            "independent": "true",
            "evidence_tier": "T2",
            "fit_for_use": "validation",
            "support_type": "plot",
            "spatial_use": "point",
            "notes": f"site={SITE};year={YEAR};height_imputed_H_D_par2013",
        })
    frame = normalize_observations(pd.DataFrame(rows))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out, index=False, encoding="utf-8")
    report = {
        "rows": int(len(frame)),
        "height_model": hd,
        "agb_p50": float(frame["agb_mg_ha"].median()),
        "agb_min": float(frame["agb_mg_ha"].min()),
        "agb_max": float(frame["agb_mg_ha"].max()),
        "lon_range": [float(frame["lon"].min()), float(frame["lon"].max())],
        "lat_range": [float(frame["lat"].min()), float(frame["lat"].max())],
        "out": str(out),
    }
    out.with_suffix(".summary.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
