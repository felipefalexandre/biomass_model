"""QC dos CSVs modernos do ORNL (2015-2018) antes de entrarem no treino.

Para cada arquivo:
- detecta o layout (virgula ou ponto-e-virgula);
- escolhe o ano com DBH e altura;
- calcula AGB por arvore com WSD (GWDD) e Chave 2005;
- agrega por parcela (area de 0,25 ha, quando o readme indica 50x50 m);
- marca plausibilidade (0 < AGBD <= 500) e cobertura de H/WSD.

Nao grava no treino: primeiro produz um relatorio de QC.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.allometry import liana_agb, palm_agb
from biomass_model.allometry.wood_density import enrich, load_wood_density


def _read(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="latin-1", low_memory=False)
    if len(frame.columns) == 1 and ";" in str(frame.columns[0]):
        frame = pd.read_csv(path, encoding="latin-1", sep=";", low_memory=False)
    return frame


def _find(frame: pd.DataFrame, pattern: str) -> str | None:
    regex = re.compile(pattern, re.I)
    for column in frame.columns:
        if regex.search(str(column).strip()):
            return str(column)
    return None


def _year_from_name(path: Path) -> int | None:
    years = [int(y) for y in re.findall(r"20\d{2}", path.name)]
    return years[0] if years else None


def _area_ha(path: Path) -> float:
    return 1.0 if "PAR_A01_2013_2018" in path.name else 0.25


def _safe(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-agbd", type=float, default=500.0)
    args = ap.parse_args()

    wood = load_wood_density()
    rows = []
    for path in sorted(Path(args.data_dir).glob("*.csv")):
        year = _year_from_name(path)
        if year is None or year < 2015:
            continue
        try:
            frame = _read(path)
        except Exception as exc:
            rows.append({"file": path.name, "status": f"erro_leitura: {exc}"})
            continue
        dbh_col = _find(frame, r"^DBH([._]20\d{2})?$")
        h_col = _find(frame, r"^Htot(c)?([._]20\d{2})?$")
        hcom_col = _find(frame, r"^Hcom([._]20\d{2})?$")
        plot_col = _find(frame, r"^(plot|plot_ID|group_code)$")
        species_col = _find(frame, r"scien")
        type_col = _find(frame, r"^type$")
        dead_col = _find(frame, r"^dead([._]20\d{2})?$")
        if not dbh_col or not plot_col:
            rows.append({"file": path.name, "status": "sem DBH/plot"})
            continue
        d = frame.copy()
        d["dap"] = pd.to_numeric(d[dbh_col], errors="coerce")
        d["h"] = pd.to_numeric(d[h_col], errors="coerce") if h_col else np.nan
        if hcom_col:
            hcom = pd.to_numeric(d[hcom_col], errors="coerce")
            d["h"] = d["h"].where(d["h"].between(2, 70), hcom.where(hcom.between(2, 70)))
        if species_col:
            d = enrich(d, species_col=species_col, table=wood)
        else:
            d["wd_g_cm3"] = 0.613
            d["wd_rank"] = "fallback"
        d = d[d["dap"].ge(10) & d["h"].between(2, 70)].copy()
        if dead_col:
            d = d[~d[dead_col].astype(str).str.upper().isin({"D", "TRUE", "1"})]
        if not len(d):
            rows.append({"file": path.name, "status": "sem arvores validas"})
            continue

        def agb(row):
            typ = str(row.get(type_col, "O")).upper() if type_col else "O"
            if typ in {"P", "PT"}:
                return palm_agb(row["dap"])
            if typ == "L":
                return liana_agb(row["dap"])
            return 0.0509 * float(row["wd_g_cm3"]) * row["dap"] ** 2 * row["h"] / 1000.0

        d["agb_mg"] = d.apply(agb, axis=1)
        area = _area_ha(path)
        plots = d.groupby(plot_col).agg(
            n=("agb_mg", "size"), agb=("agb_mg", "sum"),
        )
        plots["agb_mg_ha"] = plots["agb"] / area
        rows.append({
            "file": path.name,
            "site": path.name.split("_")[0],
            "year": year,
            "area_ha": area,
            "n_trees": int(len(d)),
            "n_plots": int(len(plots)),
            "h_coverage": float(d["h"].notna().mean()),
            "wd_species_share": float((d["wd_rank"] == "species").mean()),
            "wd_genus_share": float((d["wd_rank"] == "genus").mean()),
            "agbd_p50": float(plots["agb_mg_ha"].median()),
            "agbd_max": float(plots["agb_mg_ha"].max()),
            "plausible": bool(
                plots["agb_mg_ha"].between(0, args.max_agbd).all()
            ),
            "status": "ok" if plots["agb_mg_ha"].between(0, args.max_agbd).all()
            else "agbd_implausivel",
        })
    table = pd.DataFrame(rows)
    table.to_csv(args.out, index=False, encoding="utf-8")
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
