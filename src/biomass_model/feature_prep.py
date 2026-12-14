"""Preparacao operacional de features para o feature store.

Funcoes reutilizaveis (chamadas pelo CLI `features-prepare`) para preparar amostras novas:
- `prepare_static_features`: S2 anual + DEM + MapBiomas -> layer `static`, incremental.
- `build_veg_layer`: indices multi-ano -> layer `veg`.
- `build_climate_layer`: MERGE/CPTEC -> layer `climate`.

Sao idempotentes: usam `FeatureStore.missing` para processar so o que falta; interrupcao e
retomada sao seguras. Os fetchers/extratores sao injetaveis para teste sem rede.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pandas as pd

from .feature_store import FeatureStore


def _safe(name: str) -> str:
    return str(name).replace(":", "_").replace("/", "_").replace("\\", "_")


def _observation_years(obs: pd.DataFrame, static: pd.DataFrame) -> pd.Series:
    """Ano efetivo por observacao: feature_year do S2, senao reference_date/year."""
    years: pd.Series | None = None
    if "feature_year" in static.columns and len(static):
        by_id = static.drop_duplicates("observation_id", keep="last").set_index(
            "observation_id")
        years = obs["observation_id"].map(by_id["feature_year"])
    if "reference_date" in obs.columns:
        ref = pd.to_datetime(obs["reference_date"], errors="coerce").dt.year
        years = ref if years is None else years.fillna(ref)
    elif "year" in obs.columns:
        ref = pd.to_numeric(obs["year"], errors="coerce")
        years = ref if years is None else years.fillna(ref)
    if years is None:
        raise ValueError("observacoes sem feature_year/reference_date/year")
    return pd.to_numeric(years, errors="coerce")


def _todo(store: FeatureStore, layer: str, biome: str | None, limit: int | None,
          default_year: int | None = None, force: bool = False,
          ids: list[str] | None = None) -> pd.DataFrame:
    obs = store.observations()
    if force:
        todo = obs.copy()
    else:
        missing = set(store.missing(layer))
        todo = obs[obs["observation_id"].isin(missing)].copy()
    if ids:
        todo = todo[todo["observation_id"].isin(set(ids))].copy()
    if biome:
        todo = todo[todo["biome"].astype(str).str.contains(biome, case=False, na=False)]
    if "reference_date" in todo.columns:
        todo["year"] = pd.to_datetime(todo["reference_date"], errors="coerce").dt.year
    elif "year" in todo.columns:
        todo["year"] = todo["year"]
    else:
        todo["year"] = None
    if default_year is not None:
        todo["year"] = todo["year"].fillna(default_year)
    todo = todo.dropna(subset=["year"])
    if limit:
        todo = todo.head(limit)
    return todo


#: Deslocamentos de ano tentados quando nao ha cena S2 no ano de referencia.
#: Prefere o passado: usar S2 futuro para prever AGB de um ano anterior e vazamento.
S2_YEAR_DELTAS = (0, -1, -2, -3, -4, -5, 1, 2, 3, 4, 5)


def _used_year_from_meta(comp: Path, default: int) -> int:
    """Ano efetivamente usado no composto, lido do ``*_s2.json`` quando existir."""
    import json

    meta = comp.with_name(comp.name.replace("_s2.tif", "_s2.json"))
    if not meta.exists():
        return default
    try:
        value = json.loads(meta.read_text(encoding="utf-8")).get("year")
        return int(value) if value is not None else default
    except Exception:  # noqa: BLE001
        return default


def _process_observation(spec: dict) -> dict:
    """Extrai as features de UMA observacao (executado em processo separado por ``--jobs``).

    Nao toca no store: devolve os registros para o processo pai fazer o ``upsert`` em serie,
    evitando escrita concorrente no CSV do layer. Deve ser funcao de modulo (picklable).
    """
    from .datasets.dem import fetch_dem
    from .datasets.s2 import fetch_annual
    from .observation_features import build_observation_features

    oid = spec["oid"]
    year = int(spec["year"])
    comp = Path(spec["comp"])
    dem = Path(spec["dem"])
    feat = Path(spec["feat"])
    try:
        used_year = year
        if not comp.exists():
            used_year = None
            for delta in S2_YEAR_DELTAS:
                candidate = year + delta
                if candidate < spec["min_year"] or candidate > spec["max_year"]:
                    continue
                try:
                    fetch_annual(spec["lon"], spec["lat"], candidate, comp,
                                 size=spec["size"], max_cloud=spec["max_cloud"])
                    used_year = candidate
                    break
                except Exception:  # noqa: BLE001
                    if comp.exists():
                        comp.unlink()
                    continue
            if used_year is None:
                raise RuntimeError(f"nenhuma cena S2 em {year}+-5")
        used_year = _used_year_from_meta(comp, used_year)
        if not dem.exists():
            fetch_dem(spec["lon"], spec["lat"], dem, half=0.01)
        build_observation_features(
            pd.DataFrame([spec["row"]]), feat,
            optical_path=comp, dem_path=dem,
            mapbiomas_dir=spec["mapbiomas_dir"], half_m=spec["half_m"],
            history=True, history_start=spec["history_start"],
            # historico termina no ano da PARCELA, nunca no ano do S2 (evita futuro).
            history_end=year - 1,
        )
        features = pd.read_csv(feat)
        features["feature_year"] = used_year
        features["feature_year_offset"] = used_year - year
        return {"observation_id": oid, "ok": True, "used_year": used_year,
                "records": features.to_dict("records")}
    except Exception as exc:  # noqa: BLE001
        return {"observation_id": oid, "ok": False, "year": year,
                "error": f"{type(exc).__name__}: {str(exc)[:200]}"}


def _run_parallel(
    todo: pd.DataFrame,
    work: Path,
    store: FeatureStore,
    *,
    mapbiomas_dir: str | Path,
    size: int,
    half_m: float,
    history_start: int,
    max_cloud: int,
    jobs: int,
) -> tuple[int, int, list[dict[str, Any]]]:
    """Processa as observacoes em ``jobs`` processos e faz o upsert em serie no pai."""
    from concurrent.futures import ProcessPoolExecutor, as_completed

    specs: list[dict[str, Any]] = []
    for _, row in todo.iterrows():
        oid = row["observation_id"]
        year = int(row["year"])
        stem = f"{_safe(oid)}_{year}"
        specs.append({
            "oid": oid,
            "year": year,
            "lon": float(row["lon"]),
            "lat": float(row["lat"]),
            "row": row.to_dict(),
            "comp": str(work / f"{stem}_s2.tif"),
            "dem": str(work / f"{stem}_dem.tif"),
            "feat": str(work / f"{stem}_features.csv"),
            "mapbiomas_dir": str(mapbiomas_dir),
            "size": size,
            "half_m": half_m,
            "history_start": history_start,
            "max_cloud": max_cloud,
            "min_year": 2015,
            "max_year": 2025,
        })

    ok = failed = 0
    errors: list[dict[str, Any]] = []
    params = {"half_m": half_m, "size": size, "max_cloud": max_cloud}
    workers = max(1, min(jobs, len(specs)))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_process_observation, spec): spec for spec in specs}
        for future in as_completed(futures):
            spec = futures[future]
            try:
                result = future.result()
            except Exception as exc:  # noqa: BLE001
                failed += 1
                errors.append({"observation_id": spec["oid"], "year": spec["year"],
                               "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
                continue
            if result.get("ok"):
                frame = pd.DataFrame(result["records"])
                store.upsert_layer("static", frame, version="batch", params=params)
                ok += 1
            else:
                failed += 1
                errors.append({"observation_id": result["observation_id"],
                               "year": result.get("year"),
                               "error": result.get("error", "")})
    return ok, failed, errors


def prepare_static_features(
    store: FeatureStore,
    *,
    mapbiomas_dir: str | Path,
    biome: str | None = None,
    limit: int | None = None,
    size: int = 64,
    half_m: float = 15.0,
    history_start: int = 2007,
    work_dir: str | Path | None = None,
    dry_run: bool = False,
    default_year: int | None = None,
    force: bool = False,
    ids: list[str] | None = None,
    max_cloud: int = 40,
    jobs: int = 1,
    fetch_annual_fn: Callable | None = None,
    fetch_dem_fn: Callable | None = None,
    extract_fn: Callable | None = None,
) -> dict[str, Any]:
    """Prepara features estaticas (S2/DEM/MapBiomas) para as observacoes faltantes.

    Cada observacao e processada individualmente (janela pequena), com cache de composto/DEM
    e upsert no layer ``static``. Retomavel: observacoes ja presentes sao puladas.
    """
    from .datasets.dem import fetch_dem as _fetch_dem
    from .datasets.s2 import fetch_annual as _fetch_annual
    from .observation_features import build_observation_features as _build

    def _s2(lon, lat, year, out, **kw):
        return _fetch_annual(lon, lat, year, out, size=size, max_cloud=max_cloud)

    def _dem(lon, lat, out, **kw):
        return _fetch_dem(lon, lat, out, half=0.01)

    def _extract(frame, out, **kw):
        return _build(frame, out, **kw)

    custom_fetchers = any(fn is not None for fn in
                          (fetch_annual_fn, fetch_dem_fn, extract_fn))
    fetch_annual_fn = fetch_annual_fn or _s2
    fetch_dem_fn = fetch_dem_fn or _dem
    extract_fn = extract_fn or _extract

    todo = _todo(store, "static", biome, limit, default_year, force, ids)
    summary: dict[str, Any] = {
        "todo": int(len(todo)),
        "biomes": todo["biome"].value_counts().to_dict() if "biome" in todo else {},
    }
    if dry_run:
        cols = [c for c in ("observation_id", "lon", "lat", "year", "biome") if c in todo.columns]
        summary["preview"] = todo[cols].head(20).to_dict("records")
        summary["status"] = store.status()
        return summary

    work = Path(work_dir or "data/processed/batch_features")
    work.mkdir(parents=True, exist_ok=True)
    ok = failed = 0
    errors: list[dict[str, Any]] = []
    parallel = jobs > 1 and not custom_fetchers and len(todo) > 1
    if parallel:
        ok, failed, errors = _run_parallel(
            todo, work, store, mapbiomas_dir=mapbiomas_dir, size=size, half_m=half_m,
            history_start=history_start, max_cloud=max_cloud, jobs=jobs,
        )
    rows = todo.iterrows() if not parallel else iter(())
    for _, row in rows:
        oid = row["observation_id"]
        year = int(row["year"])
        stem = f"{_safe(oid)}_{year}"
        comp = work / f"{stem}_s2.tif"
        dem = work / f"{stem}_dem.tif"
        feat = work / f"{stem}_features.csv"
        try:
            used_year = year
            if not comp.exists():
                used_year = None
                for delta in S2_YEAR_DELTAS:
                    candidate = year + delta
                    if candidate < 2015 or candidate > 2025:
                        continue
                    try:
                        fetch_annual_fn(row["lon"], row["lat"], candidate, comp)
                        used_year = candidate
                        break
                    except Exception:
                        if comp.exists():
                            comp.unlink()
                        continue
                if used_year is None:
                    raise RuntimeError(f"nenhuma cena S2 em {year}+-5")
            used_year = _used_year_from_meta(comp, used_year)
            if not dem.exists():
                fetch_dem_fn(row["lon"], row["lat"], dem)
            extract_fn(pd.DataFrame([row]), feat, optical_path=comp, dem_path=dem,
                       mapbiomas_dir=str(mapbiomas_dir), half_m=half_m,
                       history=True, history_start=history_start, history_end=year - 1)
            features = pd.read_csv(feat)
            features["feature_year"] = used_year
            features["feature_year_offset"] = used_year - year
            store.upsert_layer("static", features, version="batch",
                               params={"half_m": half_m, "size": size,
                                       "max_cloud": max_cloud})
            ok += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            errors.append({"observation_id": oid, "year": year,
                           "error": f"{type(exc).__name__}: {str(exc)[:200]}"})

    summary.update({"ok": ok, "failed": failed, "errors": errors[:20],
                    "status": store.status()})
    (work / "batch_summary.json").write_text(
        __import__("json").dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def build_veg_layer(store: FeatureStore, composites: dict[int, str | Path],
                    force: bool = False) -> int:
    """Constroi o layer ``veg`` (indices multi-ano) para as observacoes faltantes."""
    from .vegetation import annual_index_table, temporal_summary

    obs = store.observations()
    todo = obs if force else obs[obs["observation_id"].isin(store.missing("veg"))]
    if not len(todo):
        return 0
    annual = annual_index_table(composites, todo["lon"].to_numpy(float),
                                todo["lat"].to_numpy(float))
    summ = temporal_summary(annual, sorted(composites))
    frame = pd.concat([todo[["observation_id"]].reset_index(drop=True),
                       annual.reset_index(drop=True), summ.reset_index(drop=True)], axis=1)
    return store.upsert_layer("veg", frame,
                              version="-".join(map(str, sorted(composites))),
                              params={"n_years": len(composites)})


def build_era5_layer(
    store: FeatureStore,
    era5_path: str | Path,
    *,
    climatology: str = "causal",
    clim_years: int = 10,
    reference_month: int = 7,
    include_precip: bool = False,
    force: bool = False,
    biome: str | None = None,
    limit: int | None = None,
    layer: str = "era5",
) -> dict[str, Any]:
    """Constroi o layer ``era5`` (temperatura/chuva/radiacao/umidade) por observacao.

    O ano usado e o ``feature_year`` da camada ``static`` (que registra o fallback
    temporal do S2), com fallback para ``reference_date``/``year``. A climatologia
    default e **causal** (``clim_years`` anos anteriores), evitando usar anos
    futuros nas IFN antigas (docs/116). ``include_precip=False`` (default) nao
    grava chuva do ERA5: a chuva operacional vem do MERGE/CPTEC (docs/117).

    Idempotente via ``store.missing(layer)``. Nao baixa nada: recebe o NetCDF ERA5
    ja adquirido (``fetch_era5``/``fetch_era5_bbox``).
    """
    from .features import era5_features, load_era5

    obs = store.observations()
    static = store.read_layer("static")
    years = _observation_years(obs, static)

    if force:
        todo = obs
    else:
        layer_df = store.read_layer(layer)
        stale = pd.Series(False, index=obs.index)
        if "year_used_era5" in layer_df.columns and len(layer_df):
            prev = layer_df.drop_duplicates("observation_id", keep="last").set_index(
                "observation_id")["year_used_era5"]
            prev_years = pd.to_numeric(obs["observation_id"].map(prev), errors="coerce")
            # Recalcula quando o feature_year do S2 mudou (ex.: lote chegou depois).
            stale = prev_years.notna() & years.notna() & (prev_years != years)
        missing = set(store.missing(layer))
        todo = obs[obs["observation_id"].isin(missing) | stale]
    if biome and "biome" in todo.columns:
        todo = todo[todo["biome"].astype(str).str.contains(biome, case=False, na=False)]
    if limit:
        todo = todo.head(limit)
    years = years.loc[todo.index]

    valid = years.notna()
    dropped = int((~valid).sum())
    todo = todo[valid].copy()
    years = years[valid].astype(int)
    summary: dict[str, Any] = {
        "todo": int(len(todo)), "dropped_without_year": dropped,
        "climatology": climatology, "clim_years": clim_years,
        "reference_month": reference_month,
    }
    if not len(todo):
        summary.update({"ok": 0, "status": store.status()})
        return summary

    dates = pd.to_datetime(years.astype(str) + f"-{reference_month:02d}-01")
    era5 = load_era5(era5_path)
    frame = era5_features(
        era5,
        todo["lon"].to_numpy(float),
        todo["lat"].to_numpy(float),
        dates,
        climatology=climatology,
        clim_years=clim_years,
    )
    frame.insert(0, "observation_id", todo["observation_id"].to_numpy())
    # Nome fora dos prefixos de feature (s2_/era5_/...) para nao virar preditor.
    frame.insert(1, "year_used_era5", years.to_numpy())
    rows = store.upsert_layer(
        layer, frame, version=f"era5-{climatology}",
        params={"climatology": climatology, "clim_years": clim_years,
                "reference_month": reference_month},
    )
    summary.update({
        "ok": int(len(frame)),
        "missing_monthly_t2m": int(frame["era5_t2m_c"].isna().sum()),
        "missing_climatology_t2m": int(frame["era5_t2m_clim"].isna().sum()),
        "layer_rows": int(rows),
        "years": years.value_counts().sort_index().to_dict(),
        "status": store.status(),
    })
    return summary


def build_climate_layer(
    store: FeatureStore,
    nc_path: str | Path,
    cache_path: str | Path,
    *,
    start_year: int = 2000,
    end_year: int = 2025,
    causal_years: int = 10,
    windows: tuple[int, ...] = (3, 5),
    force: bool = False,
    biome: str | None = None,
    limit: int | None = None,
    layer: str = "climate",
) -> dict[str, Any]:
    """Constroi o layer ``climate`` (chuva MERGE/CPTEC) por observacao.

    A chuva operacional vem **somente** do MERGE/CPTEC. O ano e alinhado ao
    ``feature_year`` do S2 (fallback ``reference_date``/``year``). A anomalia usa
    baseline causal de ``causal_years`` anos anteriores, sem anos futuros.
    Idempotente e com realinhamento quando o ``feature_year`` muda.
    """
    from .datasets.merge import add_multi_year_features, build_precip_cache

    obs = store.observations()
    static = store.read_layer("static")
    years = _observation_years(obs, static)

    if force:
        todo = obs
    else:
        layer_df = store.read_layer(layer)
        stale = pd.Series(False, index=obs.index)
        if "year_used_climate" in layer_df.columns and len(layer_df):
            prev = layer_df.drop_duplicates("observation_id", keep="last").set_index(
                "observation_id")["year_used_climate"]
            prev_years = pd.to_numeric(obs["observation_id"].map(prev), errors="coerce")
            stale = prev_years.notna() & years.notna() & (prev_years != years)
        missing = set(store.missing(layer))
        todo = obs[obs["observation_id"].isin(missing) | stale]
    if biome and "biome" in todo.columns:
        todo = todo[todo["biome"].astype(str).str.contains(biome, case=False, na=False)]
    if limit:
        todo = todo.head(limit)
    years = years.loc[todo.index]

    valid = years.notna()
    dropped = int((~valid).sum())
    todo = todo[valid].copy()
    years = years[valid].astype(int)
    summary: dict[str, Any] = {
        "todo": int(len(todo)), "dropped_without_year": dropped,
        "causal_years": causal_years, "windows": list(windows),
    }
    if not len(todo):
        summary.update({"ok": 0, "status": store.status()})
        return summary

    pts = todo[["observation_id", "lon", "lat"]].copy()
    cache = build_precip_cache(
        nc_path, pts, cache_path,
        start_year=start_year, end_year=end_year, causal_years=causal_years,
    )
    annual = add_multi_year_features(cache, windows=windows)
    annual = annual[annual["observation_id"].isin(todo["observation_id"])]
    year_map = pd.Series(years.to_numpy(), index=todo["observation_id"].to_numpy())
    annual["_obs_year"] = annual["observation_id"].map(year_map)
    sel = annual[annual["year"] == annual["_obs_year"]].copy()
    sel["year_used_climate"] = sel["year"].astype(int)
    sel = sel.drop(columns=["year", "_obs_year"]).drop_duplicates(
        "observation_id", keep="last")
    rows = store.upsert_layer(
        layer, sel, version=f"merge-causal-{start_year}-{end_year}",
        params={"source": "MERGE/CPTEC", "causal_years": causal_years,
                "windows": list(windows), "start_year": start_year,
                "end_year": end_year},
    )
    summary.update({
        "ok": int(len(sel)),
        "missing_precip_annual": int(sel["clim_precip_annual_mm"].isna().sum()),
        "layer_rows": int(rows),
        "years": years.value_counts().sort_index().to_dict(),
        "status": store.status(),
    })
    return summary


def build_mb_traj_layer(
    store: FeatureStore,
    mapbiomas_dir: str | Path,
    *,
    start_year: int = 2007,
    force: bool = False,
    biome: str | None = None,
    limit: int | None = None,
    layer: str = "mb_traj",
) -> dict[str, Any]:
    """Constroi o layer ``mb_traj`` (trajetória causal MapBiomas) por observação.

    Usa o **ano da parcela** (``reference_date``/``year``), nunca o
    ``feature_year`` do S2: a janela é ``start_year..ano-1``, sem futuro.
    Idempotente via ``store.missing(layer)``; camadas antigas podem ser
    recalculadas com ``force`` (docs/123, ADR-0038).
    """
    from .land_context import mapbiomas_history_trajectory

    obs = store.observations()
    if force:
        todo = obs.copy()
    else:
        missing = set(store.missing(layer))
        todo = obs[obs["observation_id"].isin(missing)].copy()
    if biome and "biome" in todo.columns:
        todo = todo[todo["biome"].astype(str).str.contains(biome, case=False, na=False)]
    year = None
    if "reference_date" in todo.columns:
        year = pd.to_datetime(todo["reference_date"], errors="coerce").dt.year
    if "year" in todo.columns:
        numeric_year = pd.to_numeric(todo["year"], errors="coerce")
        year = numeric_year if year is None else year.fillna(numeric_year)
    if year is None:
        raise ValueError("observacoes sem reference_date/year")
    todo = todo.assign(year=year).dropna(subset=["year", "lon", "lat"])
    if limit:
        todo = todo.head(limit)

    summary: dict[str, Any] = {
        "todo": int(len(todo)), "start_year": int(start_year), "ok": 0,
    }
    if not len(todo):
        summary.update({"status": store.status()})
        return summary

    frames: list[pd.DataFrame] = []
    for obs_year, group in todo.groupby("year"):
        values = mapbiomas_history_trajectory(
            mapbiomas_dir,
            group["lon"].to_numpy(float),
            group["lat"].to_numpy(float),
            int(obs_year),
            start_year=start_year,
        )
        frame = pd.DataFrame(values)
        frame.insert(0, "observation_id", group["observation_id"].to_numpy())
        frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    rows = store.upsert_layer(
        layer, out, version=f"mapbiomas-col11-history-{start_year}",
        params={"source": "MapBiomas Coleção 11", "start_year": int(start_year),
                "history_end": "parcel_year-1", "causal": True},
    )
    summary.update({
        "ok": int(len(out)),
        "layer_rows": int(rows),
        "years": todo["year"].astype(int).value_counts().sort_index().to_dict(),
        "status": store.status(),
    })
    return summary


def build_class_qc_layer(
    store: FeatureStore,
    mapbiomas_dir: str | Path,
    *,
    half_m: float = 500.0,
    force: bool = False,
    biome: str | None = None,
    limit: int | None = None,
    only_with_layer: str | None = None,
    layer: str = "class_qc",
) -> dict[str, Any]:
    """Constroi o layer ``class_qc`` (classe no ponto x buffer MapBiomas).

    Persiste o flag ``qc_low_confidence`` (divergência da maioria do buffer,
    maioria < 50% ou válidos < 50%) e as frações por grupo. As colunas usam o
    prefixo ``qc_`` (fora dos prefixos de feature: não entram no modelo).
    Idempotente via ``store.missing(layer)`` (docs/123/124).
    """
    from .features import mapbiomas_class
    from .land_context import mapbiomas_buffer_composition
    from .vegetation_mask import is_vegetation

    obs = store.observations()
    if force:
        todo = obs.copy()
    else:
        missing = set(store.missing(layer))
        todo = obs[obs["observation_id"].isin(missing)].copy()
    if only_with_layer:
        present = set(store.read_layer(only_with_layer)["observation_id"])
        todo = todo[todo["observation_id"].isin(present)].copy()
    if biome and "biome" in todo.columns:
        todo = todo[todo["biome"].astype(str).str.contains(biome, case=False, na=False)]
    year = None
    if "reference_date" in todo.columns:
        year = pd.to_datetime(todo["reference_date"], errors="coerce").dt.year
    if "year" in todo.columns:
        numeric_year = pd.to_numeric(todo["year"], errors="coerce")
        year = numeric_year if year is None else year.fillna(numeric_year)
    if year is None:
        raise ValueError("observacoes sem reference_date/year")
    todo = todo.assign(year=year).dropna(subset=["year", "lon", "lat"])
    if limit:
        todo = todo.head(limit)

    summary: dict[str, Any] = {
        "todo": int(len(todo)), "half_m": float(half_m), "ok": 0,
    }
    if not len(todo):
        summary.update({"status": store.status()})
        return summary

    frames: list[pd.DataFrame] = []
    for obs_year, group in todo.groupby("year"):
        lon = group["lon"].to_numpy(float)
        lat = group["lat"].to_numpy(float)
        comp = mapbiomas_buffer_composition(
            mapbiomas_dir, int(obs_year), lon, lat, half_m=half_m)
        point_class = pd.to_numeric(
            mapbiomas_class(mapbiomas_dir, int(obs_year), lon, lat), errors="coerce")
        frame = pd.DataFrame({"observation_id": group["observation_id"].to_numpy()})
        frame["qc_year"] = int(obs_year)
        frame["qc_point_class"] = point_class
        frame["qc_majority_class"] = comp["buf_majority_class"].to_numpy()
        frame["qc_majority_frac"] = comp["buf_majority_frac"].to_numpy()
        frame["qc_valid_frac"] = comp["buf_valid_frac"].to_numpy()
        for name in ("forest", "savanna", "pasture", "agriculture",
                     "mosaic", "natural", "vegetation"):
            frame[f"qc_{name}_frac"] = comp[f"buf_{name}_frac"].to_numpy()
        frame["qc_point_is_vegetation"] = frame["qc_point_class"].map(is_vegetation)
        frame["qc_majority_is_vegetation"] = frame["qc_majority_class"].map(is_vegetation)
        frame["qc_majority_matches_point"] = (
            frame["qc_majority_class"] == frame["qc_point_class"])
        frame["qc_low_confidence"] = (
            (~frame["qc_majority_matches_point"])
            | (frame["qc_majority_frac"] < 0.5)
            | (frame["qc_valid_frac"] < 0.5)
        )
        frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    rows = store.upsert_layer(
        layer, out, version=f"mapbiomas-buffer-{int(round(half_m))}m-v1",
        params={"source": "MapBiomas Coleção 11", "half_m": float(half_m),
                "year_source": "reference_date/year (parcela)"},
    )
    summary.update({
        "ok": int(len(out)),
        "layer_rows": int(rows),
        "low_confidence": int(out["qc_low_confidence"].sum()),
        "low_confidence_frac": float(out["qc_low_confidence"].mean()),
        "years": todo["year"].astype(int).value_counts().sort_index().to_dict(),
        "status": store.status(),
    })
    return summary
