"""Features de chuva a partir do MERGE/CPTEC (diário, 0.1 graus, NetCDF).

Leitura eficiente: agrupa os pontos por chunk espacial (256x256) do NetCDF e le um bloco
por vez; extrai a serie diaria de cada ponto e agrega por ano. O resultado e salvo em um
cache CSV por (observacao, ano) para reutilizacao futura.

Features (prefixo ``clim_``):
- precip_anual_mm, precip_dry_mm (meses secos), anomalia anual (mm e fracao),
  anomalia da estacao seca, numero de meses secos (< 100 mm).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_DRY_MONTHS = (6, 7, 8, 9, 10)
DEFAULT_BASELINE = (2000, 2020)
DRY_MONTH_MM = 100.0


def annual_climate_features(
    series: pd.Series,
    *,
    dry_months=DEFAULT_DRY_MONTHS,
    baseline=DEFAULT_BASELINE,
    causal_years: int | None = None,
    start_year: int = 2000,
    end_year: int = 2025,
    dry_month_mm: float = DRY_MONTH_MM,
) -> pd.DataFrame:
    """Agrega uma serie diaria (DatetimeIndex, mm/dia) em features anuais de chuva.

    ``causal_years`` (ex.: 10) usa, para cada ano, apenas os N anos anteriores como
    baseline de anomalia; evita que a climatologia 2000-2020 inclua anos futuros
    nas observacoes antigas. ``None`` mantem a janela fixa ``baseline``.
    """
    s = series.dropna().sort_index()
    if s.empty:
        return pd.DataFrame()
    df = pd.DataFrame({"prec": s.values}, index=s.index)
    df["year"] = df.index.year
    df["month"] = df.index.month
    ann = df.groupby("year")["prec"].agg(["sum", "count"])
    dry = df[df["month"].isin(dry_months)].groupby("year")["prec"].agg(["sum", "count"])
    mon = df.groupby(["year", "month"])["prec"].sum()

    def _bases(y: int) -> tuple[float, float]:
        if causal_years:
            first = max(int(ann.index.min()), int(y) - int(causal_years))
            base_years = [yy for yy in range(first, int(y)) if yy in ann.index]
        else:
            base_years = [yy for yy in range(baseline[0], baseline[1] + 1)
                          if yy in ann.index]
        ann_base = float(ann.loc[base_years, "sum"].mean()) if base_years else np.nan
        dry_base_years = [yy for yy in base_years if yy in dry.index]
        dry_base = (float(dry.loc[dry_base_years, "sum"].mean())
                    if dry_base_years else np.nan)
        return ann_base, dry_base

    rows = []
    for y in range(start_year, end_year + 1):
        if y not in ann.index:
            continue
        ann_base, dry_base = _bases(y)
        a_sum = float(ann.loc[y, "sum"])
        a_cnt = int(ann.loc[y, "count"])
        d_sum = float(dry.loc[y, "sum"]) if y in dry.index else np.nan
        d_cnt = int(dry.loc[y, "count"]) if y in dry.index else 0
        if a_cnt < 300:
            a_sum = np.nan
        if d_cnt < 100:
            d_sum = np.nan
        anom = a_sum - ann_base if np.isfinite(a_sum) and np.isfinite(ann_base) else np.nan
        anom_frac = anom / ann_base if np.isfinite(anom) and ann_base > 0 else np.nan
        dry_anom = d_sum - dry_base if np.isfinite(d_sum) and np.isfinite(dry_base) else np.nan
        n_dry = sum(1 for m in range(1, 13)
                    if (y, m) in mon.index and mon.loc[(y, m)] < dry_month_mm)
        rows.append({
            "year": y,
            "clim_precip_annual_mm": a_sum,
            "clim_precip_dry_mm": d_sum,
            "clim_precip_anom_mm": anom,
            "clim_precip_anom_frac": anom_frac,
            "clim_precip_dry_anom_mm": dry_anom,
            "clim_dry_months": n_dry,
        })
    return pd.DataFrame(rows)


def add_multi_year_features(
    annual: pd.DataFrame,
    *,
    windows=(3, 5),
) -> pd.DataFrame:
    """Deriva features multi-ano (janelas finais no ano) a partir da tabela anual.

    Para cada (observacao, ano) calcula, usando apenas anos <= ano (sem vazamento futuro):
    - ``clim_anom_{w}y_mm`` e ``clim_anom_{w}y_frac`` (soma/media das anomalias anuais);
    - ``clim_precip_{w}y_mean_mm`` (media da chuva anual);
    - ``clim_dry_anom_{w}y_mm`` (soma da anomalia da estacao seca);
    - ``clim_dry_years_{w}y`` (nº de anos mais secos que a climatologia, anomalia < 0);
    - ``clim_consec_dry_years`` (anos secos consecutivos terminando no ano).
    """
    rows = []
    for oid, g in annual.groupby("observation_id"):
        g = g.sort_values("year").set_index("year")
        for y in g.index:
            row = g.loc[y].to_dict()
            row["observation_id"] = oid
            row["year"] = int(y)
            for w in windows:
                years = list(range(int(y) - int(w) + 1, int(y) + 1))
                sub = g.reindex(years)
                valid = int(sub["clim_precip_annual_mm"].notna().sum())
                if valid < w:
                    row[f"clim_anom_{w}y_mm"] = np.nan
                    row[f"clim_anom_{w}y_frac"] = np.nan
                    row[f"clim_precip_{w}y_mean_mm"] = np.nan
                    row[f"clim_dry_anom_{w}y_mm"] = np.nan
                    row[f"clim_dry_years_{w}y"] = np.nan
                else:
                    row[f"clim_anom_{w}y_mm"] = float(sub["clim_precip_anom_mm"].sum())
                    row[f"clim_anom_{w}y_frac"] = float(sub["clim_precip_anom_frac"].mean())
                    row[f"clim_precip_{w}y_mean_mm"] = float(sub["clim_precip_annual_mm"].mean())
                    row[f"clim_dry_anom_{w}y_mm"] = float(sub["clim_precip_dry_anom_mm"].sum())
                    row[f"clim_dry_years_{w}y"] = int(
                        (sub["clim_precip_anom_mm"] < 0).sum())
            consec = 0
            for yy in range(int(y), int(y) - 10, -1):
                if yy in g.index and np.isfinite(g.loc[yy, "clim_precip_anom_mm"]) \
                        and g.loc[yy, "clim_precip_anom_mm"] < 0:
                    consec += 1
                else:
                    break
            row["clim_consec_dry_years"] = consec
            rows.append(row)
    return pd.DataFrame(rows)


def _nearest_index(coord: np.ndarray, value: float) -> int:
    return int(np.argmin(np.abs(coord - float(value))))


def build_precip_features(
    nc_path: str | Path,
    points: pd.DataFrame,
    *,
    dry_months=DEFAULT_DRY_MONTHS,
    baseline=DEFAULT_BASELINE,
    causal_years: int | None = None,
    start_year: int = 2000,
    end_year: int = 2025,
    time_chunk: int = 200,
) -> pd.DataFrame:
    """Calcula features de chuva por (observacao, ano) para os pontos informados.

    ``points`` precisa de colunas ``observation_id``, ``lon``, ``lat``.
    """
    import netCDF4 as nc

    pts = (points[["observation_id", "lon", "lat"]]
           .drop_duplicates("observation_id").reset_index(drop=True))
    if pts.empty:
        raise ValueError("sem pontos")

    ds = nc.Dataset(str(nc_path), "r")
    try:
        lat = np.asarray(ds.variables["lat"][:], dtype="float64")
        lon = np.asarray(ds.variables["lon"][:], dtype="float64")
        tv = ds.variables["time"]
        dates = nc.num2date(tv[:], tv.units, only_use_cftime_datetimes=False)
        times = pd.to_datetime([f"{d.year:04d}-{d.month:02d}-{d.day:02d}" for d in dates])
        v = ds.variables["prec"]
        chunk = list(v.chunking())
        cy = int(chunk[1]) if len(chunk) > 1 and chunk[1] not in (None, "contiguous") else 256
        cx = int(chunk[2]) if len(chunk) > 2 and chunk[2] not in (None, "contiguous") else 256
        iy = np.array([_nearest_index(lat, y) for y in pts["lat"]], dtype="int64")
        ix = np.array([_nearest_index(lon, x) for x in pts["lon"]], dtype="int64")
        n = len(pts)
        nt = len(times)
        series = np.full((n, nt), np.nan, dtype="float32")

        groups: dict[tuple[int, int], list[int]] = {}
        for k in range(n):
            groups.setdefault((int(iy[k]) // cy, int(ix[k]) // cx), []).append(k)
        for (gy, gx), ks in groups.items():
            y0, y1 = gy * cy, min(lat.size, (gy + 1) * cy)
            x0, x1 = gx * cx, min(lon.size, (gx + 1) * cx)
            sub_y = iy[ks] - y0
            sub_x = ix[ks] - x0
            karr = np.array(ks, dtype="int64")
            for t0 in range(0, nt, time_chunk):
                t1 = min(nt, t0 + time_chunk)
                block = v[t0:t1, y0:y1, x0:x1].astype("float32")
                block[block <= -9998.0] = np.nan
                series[karr, t0:t1] = block[:, sub_y, sub_x].T
                del block
    finally:
        ds.close()

    rows = []
    for k, r in pts.iterrows():
        feats = annual_climate_features(
            pd.Series(series[k], index=times),
            dry_months=dry_months, baseline=baseline, causal_years=causal_years,
            start_year=start_year, end_year=end_year,
        )
        if feats.empty:
            continue
        feats.insert(0, "observation_id", r["observation_id"])
        feats.insert(1, "lon", float(r["lon"]))
        feats.insert(2, "lat", float(r["lat"]))
        rows.append(feats)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def build_precip_cache(
    nc_path: str | Path,
    points: pd.DataFrame,
    out_csv: str | Path,
    **kwargs,
) -> pd.DataFrame:
    """Idempotente: calcula apenas observacoes ainda ausentes no cache e concatena."""
    out = Path(out_csv)
    if out.exists():
        existing = pd.read_csv(out)
        done = set(existing["observation_id"].astype(str))
    else:
        existing = pd.DataFrame()
        done = set()
    todo = points[~points["observation_id"].astype(str).isin(done)]
    if len(todo):
        new = build_precip_features(nc_path, todo, **kwargs)
        combined = pd.concat([existing, new], ignore_index=True) if len(existing) else new
        out.parent.mkdir(parents=True, exist_ok=True)
        combined.to_csv(out, index=False, encoding="utf-8")
    return pd.read_csv(out)
