"""Recupera o ano de referencia das UAs do IFN a partir de `ua_por_uf/ua_*.csv`.

O painel IFN (`dadosbiomassa_painel.csv`) nao tem coluna de ano; os arquivos por UF tem `data`
de coleta. Mapeia `ua -> ano` (moda; empate -> mais antigo) e preenche `year`/`reference_date`
nas observacoes do store canonico, sem alterar o arquivo original.
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import pandas as pd


def _mode_year(series: pd.Series) -> int:
    mode = series.mode()
    return int(mode.min()) if len(mode) else int(series.min())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ua-dir", default="data/raw/inventarios/sfb/ua_por_uf")
    ap.add_argument("--observations", default="data/processed/inventory_store/observations.csv")
    ap.add_argument("--out", default="data/processed/inventory_store/observations_with_year.csv")
    ap.add_argument("--out-json", default="data/reference/inventory/ifn_years.json")
    args = ap.parse_args()

    files = sorted(glob.glob(str(Path(args.ua_dir) / "ua_*.csv")))
    if not files:
        raise SystemExit("nenhum arquivo ua_*.csv")
    frames = []
    for f in files:
        d = pd.read_csv(f, sep=",", usecols=["ua", "data"], low_memory=False,
                        encoding="utf-8", encoding_errors="replace")
        frames.append(d)
    ua = pd.concat(frames, ignore_index=True).dropna(subset=["ua"])
    ua["year"] = pd.to_datetime(ua["data"].astype(str), format="%Y/%m/%d %H:%M:%S",
                                errors="coerce").dt.year
    pending = ua["year"].isna()
    if pending.any():
        ua.loc[pending, "year"] = pd.to_datetime(
            ua.loc[pending, "data"].astype(str), errors="coerce").dt.year
    ua = ua.dropna(subset=["year"]).copy()
    ua["year"] = ua["year"].astype(int)
    year_map = ua.groupby("ua")["year"].agg(_mode_year)

    obs = pd.read_csv(args.observations)
    obs["ua"] = obs["observation_id"].astype(str).str.split(":").str[1]
    obs["year"] = obs["ua"].map(year_map)
    obs["reference_date"] = obs["year"].apply(
        lambda y: f"{int(y)}-01-01" if pd.notna(y) else None)
    matched = int(obs["year"].notna().sum())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    obs.to_csv(out, index=False, encoding="utf-8")

    summary = {
        "n_observations": int(len(obs)), "matched": matched,
        "coverage": float(matched / max(len(obs), 1)),
        "ua_with_year": int(year_map.notna().sum()),
        "year_min": int(obs["year"].min()), "year_max": int(obs["year"].max()),
        "year_counts": obs["year"].value_counts().sort_index().to_dict(),
        "out": str(out),
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                   encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
