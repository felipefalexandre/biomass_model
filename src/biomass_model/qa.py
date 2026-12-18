"""QA automatizado de predicoes e mapas (R-15 / D-T16).

Toda anomalia recebe ``flag`` e ``reason``; categorias zero, NoData e fora do
dominio sao contadas separadamente; checagens de raster cobrem CRS, grade,
alinhamento e bordas. Integrado ao ``mrv-check`` e ao fluxo de mapa.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .vegetation_mask import canonical_domain_classes


def _check(name: str, status: str, count: int, detail: str) -> dict[str, Any]:
    return {"check": name, "status": status, "count": int(count), "detail": detail}


def qa_predictions(
    frame: pd.DataFrame,
    *,
    version: str | None = None,
    year: int | None = None,
    source_col: str = "source",
    class_col: str = "mapbiomas_class",
    value_col: str = "pred",
    obs_col: str | None = None,
    lo_col: str | None = "lo",
    hi_col: str | None = "hi",
    temporal_col: str = "year",
    spatial_cols: tuple[str, str] = ("pixel_row", "pixel_col"),
    temporal_drop_threshold: float = 0.5,
    max_agbd: float = 600.0,
    min_agbd: float = 0.0,
    domain_classes=None,
    check_borders: bool = True,
    duplicate_cols: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Relatorio de QA por versao/ano/fonte/classe para tabela de predicoes."""
    df = frame.copy()
    if value_col not in df.columns:
        raise KeyError(f"coluna de valor ausente: {value_col}")
    values = pd.to_numeric(df[value_col], errors="coerce").to_numpy(dtype="float64")
    domain = (tuple(domain_classes) if domain_classes is not None
              else canonical_domain_classes())
    checks: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []

    def add_anomaly(index: int, flag: str, reason: str) -> None:
        row = {"row_index": int(index), "flag": flag, "reason": reason}
        if source_col in df.columns:
            row["source"] = str(df[source_col].iloc[index])
        if class_col in df.columns:
            class_value = df[class_col].iloc[index]
            row["mapbiomas_class"] = (
                float(class_value)
                if pd.notna(class_value) and np.isfinite(pd.to_numeric(
                    class_value, errors="coerce"))
                else None
            )
        if temporal_col in df.columns:
            year_value = df[temporal_col].iloc[index]
            row["year"] = (
                int(year_value)
                if pd.notna(year_value) and np.isfinite(pd.to_numeric(
                    year_value, errors="coerce"))
                else None
            )
        anomalies.append(row)

    finite = np.isfinite(values)
    n_nonfinite = int((~finite).sum())
    checks.append(_check(
        "valores_finitos", "pass" if n_nonfinite == 0 else "fail", n_nonfinite,
        f"{n_nonfinite} nao finitos de {len(values)}",
    ))
    for idx in np.nonzero(~finite)[0]:
        add_anomaly(int(idx), "valor_nao_finito", "valor ausente/NaN/inf")

    below = finite & (values < float(min_agbd))
    above = finite & (values > float(max_agbd))
    n_range = int(below.sum() + above.sum())
    checks.append(_check(
        "faixa_agbd", "pass" if n_range == 0 else "warn", n_range,
        f"{int(below.sum())} <{min_agbd}; {int(above.sum())} >{max_agbd}",
    ))
    for idx in np.nonzero(below)[0]:
        add_anomaly(int(idx), "abaixo_faixa", f"valor {values[idx]} < {min_agbd}")
    for idx in np.nonzero(above)[0]:
        add_anomaly(int(idx), "acima_faixa", f"valor {values[idx]} > {max_agbd}")

    # duplicatas espaciais/temporais
    key_cols = [c for c in (*spatial_cols, temporal_col) if c in df.columns]
    if duplicate_cols is not None:
        missing_dup = [c for c in duplicate_cols if c not in df.columns]
        if missing_dup:
            checks.append(_check(
                "duplicatas_espaciais_temporais", "not_available", 0,
                f"colunas de duplicata ausentes: {missing_dup}",
            ))
        else:
            subset = list(duplicate_cols)
            dup_mask = df.duplicated(subset=subset, keep=False)
            n_dup = int(dup_mask.sum())
            checks.append(_check(
                "duplicatas_espaciais_temporais", "pass" if n_dup == 0 else "fail",
                n_dup, f"{n_dup} linhas duplicadas em {subset}",
            ))
            for idx in np.nonzero(dup_mask.to_numpy())[0]:
                add_anomaly(int(idx), "duplicata_espacial_temporal",
                            f"chave duplicada em {subset}")
    elif spatial_cols[0] in df.columns and spatial_cols[1] in df.columns:
        subset = key_cols if temporal_col in df.columns else list(spatial_cols)
        dup_mask = df.duplicated(subset=subset, keep=False)
        n_dup = int(dup_mask.sum())
        checks.append(_check(
            "duplicatas_espaciais_temporais", "pass" if n_dup == 0 else "fail",
            n_dup, f"{n_dup} linhas duplicadas em {subset}",
        ))
        for idx in np.nonzero(dup_mask.to_numpy())[0]:
            add_anomaly(int(idx), "duplicata_espacial_temporal",
                        f"chave duplicada em {subset}")
    else:
        checks.append(_check(
            "duplicatas_espaciais_temporais", "not_available", 0,
            "pixel_row/pixel_col ausentes",
        ))

    # bordas (celulas na borda do grid inferido)
    if not check_borders:
        checks.append(_check(
            "bordas", "not_available", 0,
            "checagem de bordas desativada (tabela sem grid)",
        ))
    elif spatial_cols[0] in df.columns and spatial_cols[1] in df.columns:
        rows = pd.to_numeric(df[spatial_cols[0]], errors="coerce")
        cols = pd.to_numeric(df[spatial_cols[1]], errors="coerce")
        border = rows.isin([rows.min(), rows.max()]) | cols.isin([cols.min(), cols.max()])
        n_border = int(border.fillna(False).sum())
        checks.append(_check(
            "bordas", "pass" if n_border == 0 else "warn", n_border,
            f"{n_border} linhas na borda do grid ({rows.min()}..{rows.max()}, "
            f"{cols.min()}..{cols.max()})",
        ))
        for idx in np.nonzero(border.fillna(False).to_numpy())[0]:
            add_anomaly(int(idx), "borda_grid", "celula na borda do grid")
    else:
        checks.append(_check("bordas", "not_available", 0,
                             "coordenadas de grid ausentes"))

    # declive temporal abrupto por celula
    if (spatial_cols[0] in df.columns and spatial_cols[1] in df.columns
            and temporal_col in df.columns):
        work = pd.DataFrame({
            "r": df[spatial_cols[0]], "c": df[spatial_cols[1]],
            "year": pd.to_numeric(df[temporal_col], errors="coerce"),
            "value": values, "index": np.arange(len(df)),
        }).dropna(subset=["year"]).sort_values(["r", "c", "year"])
        abrupt = 0
        for _, group in work.groupby(["r", "c"], sort=False):
            if len(group) < 2:
                continue
            prev = group["value"].shift(1).to_numpy(dtype="float64")
            cur = group["value"].to_numpy(dtype="float64")
            idxs = group["index"].to_numpy()
            with np.errstate(divide="ignore", invalid="ignore"):
                rel = (cur - prev) / np.maximum(np.abs(prev), 1.0)
            drop = np.isfinite(rel) & (rel < -float(temporal_drop_threshold))
            for pos in np.nonzero(drop)[0]:
                abrupt += 1
                add_anomaly(int(idxs[pos]), "declive_temporal_abrupto",
                            f"queda relativa {rel[pos]:.2f} > limiar "
                            f"{temporal_drop_threshold}")
        checks.append(_check(
            "consistencia_temporal_declive", "pass" if abrupt == 0 else "warn",
            abrupt, f"{abrupt} quedas relativas > {temporal_drop_threshold}",
        ))
    else:
        checks.append(_check(
            "consistencia_temporal_declive", "not_available", 0,
            "pixel_row/pixel_col/year ausentes",
        ))

    # zero x NoData x fora do dominio
    nodata_mask = (
        df["nodata_flag"].astype(str).str.lower().isin({"true", "1", "yes"}).to_numpy()
        if "nodata_flag" in df.columns else ~finite
    )
    zero_mask = finite & (values == 0.0)
    if class_col in df.columns:
        cls = pd.to_numeric(df[class_col], errors="coerce")
        outside_mask = cls.notna() & ~cls.isin(list(domain)).to_numpy()
        if "outside_domain_flag" in df.columns:
            outside_flag = df["outside_domain_flag"].astype(str).str.lower().isin(
                {"true", "1", "yes"})
            outside_mask = outside_mask | outside_flag.to_numpy()
    else:
        cls = None
        outside_mask = np.zeros(len(df), dtype=bool)
    overlap = int((zero_mask & nodata_mask).sum())
    checks.append(_check(
        "zero_nodata_fora_dominio",
        "pass" if overlap == 0 else "fail",
        overlap,
        f"zero={int(zero_mask.sum())}, nodata={int(nodata_mask.sum())}, "
        f"fora_dominio={int(outside_mask.sum())}, sobreposicao_zero_nodata={overlap}",
    ))
    for idx in np.nonzero(outside_mask)[0]:
        add_anomaly(int(idx), "fora_dominio",
                    "classe fora do dominio canonico/flag outside_domain")
    if overlap:
        for idx in np.nonzero(zero_mask & nodata_mask)[0]:
            add_anomaly(int(idx), "zero_e_nodata", "linha marcada como zero e NoData")

    # CRS/grade (tabular: coluna crs, se houver)
    if "crs" in df.columns:
        missing_crs = int(df["crs"].astype(str).str.strip().eq("").sum())
        checks.append(_check(
            "crs", "pass" if missing_crs == 0 else "fail", missing_crs,
            f"{missing_crs} linhas sem CRS",
        ))
        for idx in np.nonzero(df["crs"].astype(str).str.strip().eq("").to_numpy())[0]:
            add_anomaly(int(idx), "crs_ausente", "CRS ausente/vazio")
    else:
        checks.append(_check("crs", "not_available", 0,
                             "coluna crs ausente na tabela"))

    # intervalo de incerteza (se presente)
    if (lo_col and hi_col and lo_col in df.columns and hi_col in df.columns):
        lo = pd.to_numeric(df[lo_col], errors="coerce")
        hi = pd.to_numeric(df[hi_col], errors="coerce")
        invalid_interval = int(((lo > hi) & lo.notna() & hi.notna()).sum())
        checks.append(_check(
            "intervalo_ordenado", "pass" if invalid_interval == 0 else "fail",
            invalid_interval, f"{invalid_interval} linhas com lo > hi",
        ))

    # resumo por fonte/classe
    by_source = (
        {str(k): int(v) for k, v in df[source_col].astype(str).value_counts().items()}
        if source_col in df.columns else {}
    )
    by_class = (
        {str(int(float(k))): int(v)
         for k, v in pd.to_numeric(df[class_col], errors="coerce")
         .dropna().astype(int).value_counts().items()}
        if class_col in df.columns else {}
    )
    anomalies_by_source: dict[str, int] = {}
    for item in anomalies:
        if "source" in item:
            anomalies_by_source[item["source"]] = anomalies_by_source.get(item["source"], 0) + 1
    statuses = {c["status"] for c in checks}
    status = "fail" if "fail" in statuses else ("warn" if "warn" in statuses else "pass")
    return {
        "schema_version": "qa_predictions_v1",
        "version": version,
        "year": year,
        "n": int(len(df)),
        "status": status,
        "checks": checks,
        "anomalies": anomalies,
        "n_anomalies": int(len(anomalies)),
        "by_source": by_source,
        "by_class": by_class,
        "anomalies_by_source": anomalies_by_source,
        "note": "Toda anomalia tem flag e reason; zero, NoData e fora do dominio sao separados.",
    }


def qa_raster_map(
    raster_path: str | Path,
    *,
    version: str | None = None,
    year: int | None = None,
    value_band: int = 1,
    class_band: int | None = None,
    class_raster: str | Path | None = None,
    max_agbd: float = 600.0,
    min_agbd: float = 0.0,
    domain_classes=None,
) -> dict[str, Any]:
    """QA de raster de mapa: CRS, grade, nodata/faixa/bordas e alinhamento."""
    import rasterio

    domain = (tuple(domain_classes) if domain_classes is not None
              else canonical_domain_classes())
    path = Path(raster_path)
    checks: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    with rasterio.open(path) as ds:
        crs = ds.crs
        transform = ds.transform
        profile_ok = crs is not None
        checks.append(_check(
            "crs", "pass" if profile_ok else "fail", 0 if profile_ok else 1,
            f"crs={crs}",
        ))
        if not profile_ok:
            anomalies.append({"flag": "raster_sem_crs", "reason": "raster sem CRS",
                              "row_index": None})
        rotated = not (np.isclose(transform.b, 0.0) and np.isclose(transform.d, 0.0))
        checks.append(_check(
            "grade_nao_rotacionada", "pass" if not rotated else "fail",
            1 if rotated else 0,
            f"transform={tuple(transform)[:6]}",
        ))
        if rotated:
            anomalies.append({"flag": "grade_rotacionada",
                              "reason": "transform com rotacao",
                              "row_index": None})
        data = ds.read(value_band).astype("float64")
        if ds.nodata is not None and np.isfinite(ds.nodata):
            data = np.where(data == ds.nodata, np.nan, data)
        finite = np.isfinite(data)
        n_nodata = int((~finite).sum())
        n_zero = int((finite & (data == 0)).sum())
        below = finite & (data < float(min_agbd))
        above = finite & (data > float(max_agbd))
        checks.append(_check(
            "valores_finitos", "pass" if n_nodata == 0 else "warn", n_nodata,
            f"{n_nodata} pixeis NoData de {data.size}",
        ))
        checks.append(_check(
            "zero_nodata", "pass" if not (finite & ~finite).any() else "fail",
            n_zero, f"zero={n_zero}, nodata={n_nodata}, sobreposicao=0",
        ))
        n_range = int(below.sum() + above.sum())
        checks.append(_check(
            "faixa_agbd", "pass" if n_range == 0 else "warn", n_range,
            f"{int(below.sum())} <{min_agbd}; {int(above.sum())} >{max_agbd}",
        ))
        edge_vals = np.concatenate([
            data[0, :], data[-1, :], data[:, 0], data[:, -1],
        ])
        edge_valid = float(np.isfinite(edge_vals).mean()) if edge_vals.size else 0.0
        checks.append(_check(
            "bordas", "pass" if edge_valid >= 0.5 else "warn",
            int((~np.isfinite(edge_vals)).sum()),
            f"fracao valida na borda={edge_valid:.3f}",
        ))
        if n_zero:
            anomalies.append({"flag": "zero_agb", "reason": f"{n_zero} pixeis com AGB=0",
                              "row_index": None})
        if above.any():
            anomalies.append({"flag": "acima_faixa",
                              "reason": f"{int(above.sum())} pixeis >{max_agbd}",
                              "row_index": None})
        if class_band is not None or class_raster is not None:
            if class_raster is not None:
                with rasterio.open(class_raster) as cls_ds:
                    aligned = (
                        cls_ds.crs == ds.crs and cls_ds.transform == ds.transform
                        and cls_ds.width == ds.width and cls_ds.height == ds.height
                    )
                    cls_arr = cls_ds.read(1).astype("float64")
                checks.append(_check(
                    "alinhamento_class_raster", "pass" if aligned else "fail",
                    0 if aligned else 1,
                    "raster de classe alinhado" if aligned else
                    "CRS/transform/dimensoes divergentes",
                ))
                if not aligned:
                    anomalies.append({"flag": "class_raster_desalinhado",
                                      "reason": "CRS/transform/dimensoes divergentes",
                                      "row_index": None})
            else:
                cls_arr = ds.read(class_band).astype("float64")
            outside = np.isfinite(cls_arr) & ~np.isin(cls_arr, list(domain))
            checks.append(_check(
                "fora_dominio", "warn" if outside.any() else "pass",
                int(outside.sum()),
                f"{int(outside.sum())} pixeis com classe fora do dominio",
            ))
            if outside.any():
                anomalies.append({"flag": "fora_dominio",
                                  "reason": f"{int(outside.sum())} pixeis fora do dominio",
                                  "row_index": None})
    statuses = {c["status"] for c in checks}
    status = "fail" if "fail" in statuses else ("warn" if "warn" in statuses else "pass")
    return {
        "schema_version": "qa_raster_v1",
        "raster": str(path),
        "version": version,
        "year": year,
        "status": status,
        "checks": checks,
        "anomalies": anomalies,
        "n_anomalies": int(len(anomalies)),
        "note": "Toda anomalia de raster tem flag e reason; zero e NoData sao separados.",
    }


def qa_raster_sweep(
    raster_paths,
    *,
    version: str | None = None,
    year: int | None = None,
    value_band: int = 1,
    class_band: int | None = None,
    class_raster: str | Path | None = None,
    max_agbd: float = 600.0,
    min_agbd: float = 0.0,
    domain_classes=None,
) -> dict[str, Any]:
    """Varredura read-only de varios rasters com agregacao por status/flag."""
    import hashlib

    def _sha256(path: Path) -> str | None:
        if not path.exists() or not path.is_file():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    items: list[dict[str, Any]] = []
    for raw_path in raster_paths:
        path = Path(raw_path)
        sha = _sha256(path)
        size = int(path.stat().st_size) if path.exists() else None
        try:
            report = qa_raster_map(
                path, version=version, year=year, value_band=value_band,
                class_band=class_band, class_raster=class_raster,
                max_agbd=max_agbd, min_agbd=min_agbd,
                domain_classes=domain_classes,
            )
            item = {"path": path.as_posix(), "sha256": sha, "bytes": size, **report}
        except Exception as exc:  # noqa: BLE001
            item = {
                "path": path.as_posix(),
                "sha256": sha,
                "bytes": size,
                "schema_version": "qa_raster_v1",
                "version": version,
                "year": year,
                "status": "fail",
                "checks": [],
                "anomalies": [{
                    "flag": "raster_unreadable",
                    "reason": f"{type(exc).__name__}: {str(exc)[:200]}",
                    "row_index": None,
                }],
                "n_anomalies": 1,
                "note": "falha ao abrir/ler raster; registrado como anomalia fail",
            }
        items.append(item)

    by_status = {"pass": 0, "warn": 0, "fail": 0}
    by_flag: dict[str, int] = {}
    by_check_status: dict[str, dict[str, int]] = {}
    for item in items:
        status = str(item.get("status", "fail"))
        by_status[status] = by_status.get(status, 0) + 1
        for anomaly in item.get("anomalies", []):
            flag = str(anomaly.get("flag", "sem_flag"))
            by_flag[flag] = by_flag.get(flag, 0) + 1
        for check in item.get("checks", []):
            name = str(check.get("check"))
            cstatus = str(check.get("status"))
            by_check_status.setdefault(name, {})
            by_check_status[name][cstatus] = by_check_status[name].get(cstatus, 0) + 1
    if not items:
        overall = "not_available"
    elif by_status.get("fail", 0):
        overall = "fail"
    elif by_status.get("warn", 0):
        overall = "warn"
    else:
        overall = "pass"
    return {
        "schema_version": "qa_raster_sweep_v1",
        "version": version,
        "year": year,
        "n_rasters": int(len(items)),
        "status": overall,
        "by_status": by_status,
        "by_flag": by_flag,
        "by_check_status": by_check_status,
        "items": items,
        "note": "Varredura read-only: nenhum raster e alterado/regravado; toda "
                "anomalia tem flag+reason; discrepancia e achado com dono/ticket.",
    }


def triage_raster_sweep(
    sweep_report: dict[str, Any],
    *,
    derived_from: dict[str, Any] | None = None,
    border_strip_cells: int = 4,
    structural_nodata_fraction: float = 0.10,
    expected_owner: str = "QA/geoespacial",
) -> dict[str, Any]:
    """Triagem D-T39 dos warns de ``qa_raster_sweep_v1`` (somente leitura).

    Esperado: warn apenas em ``valores_finitos``/``bordas``, sem anomalias,
    com NoData estrutural (fracao >= limiar ou todo NoData na faixa externa
    de ``border_strip_cells``). Qualquer outro warn vira anomalia com dono e
    ticket. Le os rasters apenas para medir o padrao de NoData; nao regrava.
    """
    import hashlib

    import rasterio

    if not isinstance(sweep_report, dict) or "items" not in sweep_report:
        raise ValueError("triage_raster_sweep exige relatorio qa_raster_sweep_v1")

    def _sha256(path: Path) -> str | None:
        if not path.exists() or not path.is_file():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _pattern(path: Path) -> dict[str, Any]:
        with rasterio.open(path) as ds:
            data = ds.read(1).astype("float64")
            if ds.nodata is not None and np.isfinite(ds.nodata):
                data = np.where(data == ds.nodata, np.nan, data)
        nd = ~np.isfinite(data)
        h, w = nd.shape
        n = int(nd.sum())
        frac = float(n / nd.size) if nd.size else 0.0
        rows, cols = np.nonzero(nd)
        outer = (
            (rows < int(border_strip_cells))
            | (rows >= h - int(border_strip_cells))
            | (cols < int(border_strip_cells))
            | (cols >= w - int(border_strip_cells))
        )
        all_outer = bool(n > 0 and outer.all())
        if n == 0:
            pattern = "sem_nodata"
        elif all_outer:
            pattern = "faixa_externa_recorte"
        elif frac >= float(structural_nodata_fraction):
            pattern = "mascara_estrutural_dominio_ou_recorte"
        else:
            pattern = "nodata_interior_isolado"
        return {
            "shape": [int(h), int(w)],
            "nodata_count": n,
            "nodata_fraction": round(frac, 6),
            "all_nodata_in_outer_strip": all_outer,
            "pattern": pattern,
        }

    items: list[dict[str, Any]] = []
    n_pass = 0
    by_classification: dict[str, int] = {}
    by_pattern: dict[str, int] = {}
    by_check: dict[str, dict[str, int]] = {}
    anomalies: list[dict[str, Any]] = []
    for item in sweep_report.get("items", []):
        status = str(item.get("status", "fail"))
        if status == "pass":
            n_pass += 1
            continue
        path = Path(str(item.get("path")))
        current_sha = _sha256(path)
        reasons: list[str] = []
        checks = item.get("checks", [])
        warn_or_fail_checks = [
            c for c in checks if str(c.get("status")) in {"warn", "fail"}
        ]
        classification = "anomaly"
        nodata_info: dict[str, Any] | None = None
        if (
            status == "warn"
            and int(item.get("n_anomalies", 0)) == 0
            and warn_or_fail_checks
            and all(str(c.get("status")) == "warn" for c in warn_or_fail_checks)
            and all(str(c.get("check")) in {"valores_finitos", "bordas"}
                    for c in warn_or_fail_checks)
        ):
            if item.get("sha256") and current_sha != item.get("sha256"):
                reasons.append("raster alterado desde o sweep (sha256 divergente)")
            elif not path.exists():
                reasons.append("raster ausente no caminho do sweep")
            else:
                try:
                    nodata_info = _pattern(path)
                except Exception as exc:  # noqa: BLE001
                    reasons.append(f"raster ilegivel: {type(exc).__name__}: {exc}")
                if nodata_info is not None:
                    expected_pattern = (
                        nodata_info["pattern"] == "faixa_externa_recorte"
                        or (
                            nodata_info["pattern"]
                            == "mascara_estrutural_dominio_ou_recorte"
                            and nodata_info["nodata_fraction"]
                            >= float(structural_nodata_fraction)
                        )
                    )
                    if expected_pattern:
                        classification = "expected_domain_or_clip_nodata"
                    else:
                        reasons.append(
                            "warn sem NoData estrutural de dominio/recorte "
                            f"(pattern={nodata_info['pattern']}, "
                            f"frac={nodata_info['nodata_fraction']})"
                        )
        else:
            if int(item.get("n_anomalies", 0)) > 0:
                reasons.append(
                    f"{int(item['n_anomalies'])} anomalias com flag no sweep"
                )
            if any(str(c.get("status")) == "fail" for c in checks):
                reasons.append("checagem fail no sweep")
            if str(item.get("status")) == "fail":
                reasons.append("status fail no sweep")
            if not reasons:
                reasons.append("warn nao classificado como esperado pela politica D-T39")

        expected = classification == "expected_domain_or_clip_nodata"
        stem = path.stem
        ticket = None if expected else f"G6-RASTER-{stem}"
        next_command = (
            "manter aviso classificado como esperado; reexecutar "
            "python tools/qa_raster_sweep.py apos regenerar o mapa; nenhum raster regravado"
            if expected else
            f"revisar o raster/regenerar o mapa e reexecutar python tools/qa_raster_sweep.py; "
            f"abrir ticket {ticket}"
        )
        check_rows = []
        for c in warn_or_fail_checks:
            name = str(c.get("check"))
            if expected and str(c.get("status")) == "warn":
                cclass = "expected_domain_or_clip_nodata"
                creason = (
                    f"NoData estrutural de dominio/recorte (fracao="
                    f"{nodata_info['nodata_fraction']}, pattern={nodata_info['pattern']})"
                    if nodata_info else "warn esperado pela politica D-T39"
                )
            else:
                cclass = "anomaly"
                creason = str(c.get("detail"))
            by_check.setdefault(name, {"expected": 0, "anomaly": 0})
            by_check[name]["expected" if cclass.startswith("expected") else "anomaly"] += 1
            check_rows.append({
                "check": name,
                "check_status": str(c.get("status")),
                "classification": cclass,
                "reason": creason,
                "count": int(c.get("count", 0)),
            })
        pattern_name = (
            nodata_info["pattern"] if nodata_info else (
                "anomalia_com_flag" if reasons else "nao_avaliado"
            )
        )
        by_classification[classification] = by_classification.get(classification, 0) + 1
        by_pattern[pattern_name] = by_pattern.get(pattern_name, 0) + 1
        row = {
            "path": path.as_posix(),
            "sha256": item.get("sha256"),
            "current_sha256": current_sha,
            "status": status,
            "classification": classification,
            "expected": bool(expected),
            "reasons": reasons,
            "owner": expected_owner,
            "ticket": ticket,
            "next_command": next_command,
            "nodata_pattern": nodata_info,
            "checks": check_rows,
            "anomalies": item.get("anomalies", []),
        }
        items.append(row)
        if not expected:
            anomalies.append({
                "path": path.as_posix(),
                "ticket": ticket,
                "owner": expected_owner,
                "reasons": reasons,
                "next_command": next_command,
                "flags": [a.get("flag") for a in item.get("anomalies", [])],
            })

    n_expected = int(sum(1 for i in items if i["expected"]))
    n_anomalies = int(len(items) - n_expected)
    return {
        "schema_version": "g6_raster_warn_triage_v1",
        "derived_from": derived_from or {},
        "policy": {
            "fail": "anomalia bloqueante com dono/ticket",
            "warn_expected": "somente valores_finitos/bordas, n_anomalies=0 e "
                             "NoData estrutural (fracao >= "
                             f"{structural_nodata_fraction} ou todo NoData na faixa "
                             f"externa de {border_strip_cells} celulas)",
            "warn_anomaly": "qualquer outro warn vira anomalia com dono e ticket",
            "g6_status": "parcial ate nao haver fail e todos os warn classificados",
        },
        "n_pass_sweep": int(n_pass),
        "n_warn_or_fail": int(len(items)),
        "n_expected": n_expected,
        "n_anomalies": n_anomalies,
        "by_classification": by_classification,
        "by_pattern": by_pattern,
        "by_check": by_check,
        "items": items,
        "anomalies": anomalies,
        "g6_status": "parcial",
        "all_warn_classified": bool(len(items) == n_expected + n_anomalies),
        "note": "Triagem read-only D-T39: avisos esperados de NoData de dominio/recorte "
                "sao classificados com dono e proximo comando; anomalias recebem ticket; "
                "G6 permanece parcial e nenhum raster e alterado/regravado.",
    }


def qa_table_sweep(table_specs) -> dict[str, Any]:
    """Varredura read-only de QA em tabelas com agregacao por status/flag.

    ``table_specs``: iteravel de dicts ``{"path": ..., "qa": {...}}`` (kwargs
    de ``qa_predictions``). Nenhuma tabela e alterada/regravada.
    """
    import hashlib

    def _sha256(path: Path) -> str | None:
        if not path.exists() or not path.is_file():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    items: list[dict[str, Any]] = []
    for spec in table_specs:
        path = Path(spec["path"])
        kwargs = dict(spec.get("qa") or {})
        sha = _sha256(path)
        size = int(path.stat().st_size) if path.exists() else None
        try:
            frame = pd.read_csv(path, low_memory=False)
            report = qa_predictions(frame, **kwargs)
            by_flag: dict[str, int] = {}
            for anomaly in report.get("anomalies", []):
                flag = str(anomaly.get("flag", "sem_flag"))
                by_flag[flag] = by_flag.get(flag, 0) + 1
            checks_by_name = {
                str(c["check"]): {
                    "status": str(c["status"]),
                    "count": int(c["count"]),
                    "detail": str(c["detail"]),
                }
                for c in report.get("checks", [])
            }
            item = {
                "path": path.as_posix(),
                "label": spec.get("label") or path.as_posix(),
                "sha256": sha,
                "bytes": size,
                "schema_version": report["schema_version"],
                "n": report["n"],
                "status": report["status"],
                "checks": report["checks"],
                "checks_by_name": checks_by_name,
                "anomalies": report["anomalies"],
                "n_anomalies": report["n_anomalies"],
                "by_flag": by_flag,
                "by_source": report.get("by_source", {}),
                "by_class": report.get("by_class", {}),
                "anomalies_by_source": report.get("anomalies_by_source", {}),
            }
        except Exception as exc:  # noqa: BLE001
            item = {
                "path": path.as_posix(),
                "label": spec.get("label") or path.as_posix(),
                "sha256": sha,
                "bytes": size,
                "schema_version": "qa_predictions_v1",
                "n": None,
                "status": "fail",
                "checks": [],
                "checks_by_name": {},
                "anomalies": [{
                    "row_index": None,
                    "flag": "table_unreadable",
                    "reason": f"{type(exc).__name__}: {str(exc)[:200]}",
                }],
                "n_anomalies": 1,
                "by_flag": {"table_unreadable": 1},
                "by_source": {},
                "by_class": {},
                "anomalies_by_source": {},
            }
        items.append(item)

    by_status = {"pass": 0, "warn": 0, "fail": 0}
    by_flag: dict[str, int] = {}
    by_check_status: dict[str, dict[str, int]] = {}
    by_table: dict[str, str] = {}
    for item in items:
        status = str(item.get("status", "fail"))
        by_status[status] = by_status.get(status, 0) + 1
        by_table[str(item["path"])] = status
        for flag, count in item.get("by_flag", {}).items():
            by_flag[str(flag)] = by_flag.get(str(flag), 0) + int(count)
        for check in item.get("checks", []):
            name = str(check.get("check"))
            cstatus = str(check.get("status"))
            by_check_status.setdefault(name, {})
            by_check_status[name][cstatus] = by_check_status[name].get(cstatus, 0) + 1
    if not items:
        overall = "not_available"
    elif by_status.get("fail", 0):
        overall = "fail"
    elif by_status.get("warn", 0):
        overall = "warn"
    else:
        overall = "pass"
    return {
        "schema_version": "qa_table_sweep_v1",
        "n_tables": int(len(items)),
        "status": overall,
        "by_status": by_status,
        "by_flag": by_flag,
        "by_check_status": by_check_status,
        "by_table": by_table,
        "items": items,
        "note": "Varredura read-only: nenhuma tabela e alterada; toda anomalia tem "
                "flag e reason; achados recebem dono/ticket na triagem do relatorio.",
    }


def qa_table_finding_rows(
    frame: pd.DataFrame,
    *,
    value_col: str,
    unit_label: str = "Mg ha-1",
    id_col: str = "observation_id",
    source_col: str = "source",
    year_col: str = "year",
    ua_col: str | None = "ua",
    class_col: str = "mapbiomas_class",
    equation_col: str | None = "allometric_equation",
    definition_col: str | None = "biomass_definition",
    max_agbd: float = 600.0,
    min_agbd: float = 0.0,
    domain_classes=None,
) -> dict[str, Any]:
    """Detalhe read-only por linha de achados (>faixa e fora do dominio).

    Reutiliza a politica do QA de tabelas: cada linha recebe ``flags`` e
    ``reason``; nenhuma linha e removida/alterada. Serve ao diagnostico dos
    achados legados de ``ready.csv`` (D-T43).
    """
    domain = (tuple(domain_classes) if domain_classes is not None
              else canonical_domain_classes())
    values = pd.to_numeric(frame[value_col], errors="coerce")
    cls = (
        pd.to_numeric(frame[class_col], errors="coerce")
        if class_col in frame.columns
        else pd.Series(np.nan, index=frame.index)
    )

    def _pick(idx: Any, col: str | None) -> Any:
        if not col or col not in frame.columns:
            return None
        val = frame.at[idx, col]
        if val is None:
            return None
        try:
            if pd.isna(val):
                return None
        except (TypeError, ValueError):
            pass
        if isinstance(val, (np.integer,)):
            return int(val)
        if isinstance(val, (np.floating, float)):
            out = float(val)
            return out
        if isinstance(val, (int,)):
            return int(val)
        return str(val)

    rows: list[dict[str, Any]] = []
    for idx in frame.index:
        value = values.loc[idx]
        class_value = cls.loc[idx]
        flags: list[str] = []
        reasons: list[str] = []
        if np.isfinite(value) and (
            float(value) > float(max_agbd) or float(value) < float(min_agbd)
        ):
            flag = "acima_faixa" if float(value) > float(max_agbd) else "abaixo_faixa"
            flags.append(flag)
            reasons.append(
                f"{flag}: valor {float(value):.6g} fora da faixa "
                f"[{min_agbd}, {max_agbd}] {unit_label}"
            )
        if pd.notna(class_value) and float(class_value) not in domain:
            flags.append("fora_dominio")
            cls_display = (
                int(float(class_value))
                if float(class_value).is_integer() else float(class_value)
            )
            reasons.append(
                f"fora_dominio: mapbiomas_class {cls_display} fora do dominio "
                "canonico de vegetacao"
            )
        if not flags:
            continue
        rows.append({
            "row_index": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
            "id": _pick(idx, id_col),
            "source": _pick(idx, source_col),
            "year": _pick(idx, year_col),
            "ua": _pick(idx, ua_col),
            "class": _pick(idx, class_col),
            "value_mg_ha": _pick(idx, value_col),
            "unit": unit_label,
            "allometric_equation": _pick(idx, equation_col),
            "biomass_definition": _pick(idx, definition_col),
            "flags": flags,
            "reason": "; ".join(reasons),
        })
    by_flag: dict[str, int] = {}
    for row in rows:
        for flag in row["flags"]:
            by_flag[flag] = by_flag.get(flag, 0) + 1
    return {
        "schema_version": "qa_table_finding_rows_v1",
        "value_col": value_col,
        "unit": unit_label,
        "min_agbd": float(min_agbd),
        "max_agbd": float(max_agbd),
        "domain_classes": [int(c) for c in domain],
        "n": int(len(rows)),
        "by_flag": by_flag,
        "rows": rows,
        "note": "Detalhe read-only: cada linha tem flags e reason; nenhuma linha "
                "e removida ou alterada.",
    }


__all__ = [
    "qa_predictions",
    "qa_raster_map",
    "qa_raster_sweep",
    "triage_raster_sweep",
    "qa_table_sweep",
    "qa_table_finding_rows",
]
