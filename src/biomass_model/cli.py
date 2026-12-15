"""CLI de aquisicao de dados: `python -m biomass_model.cli <comando>`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import catalog, credentials


def _warn_if_diagnostic(info: dict) -> None:
    """Emite aviso em stderr quando o resultado é diagnóstico/legado."""
    if isinstance(info, dict) and info.get("diagnostic_only"):
        print(
            "AVISO: resultado diagnóstico (contrato legado/domínio vazio); "
            "não é produto oficial validado.",
            file=sys.stderr,
        )


def _parse_domain_classes(text: str | None, *, context: str) -> tuple[int, ...]:
    """Converte ``--domain-classes`` em domínio validado; None usa o canônico."""
    from .vegetation_mask import canonical_domain_classes, validate_domain_classes

    if text is None:
        return canonical_domain_classes()
    parts = [part.strip() for part in str(text).split(",") if part.strip()]
    codes: list[int] = []
    for part in parts:
        try:
            codes.append(int(part))
        except ValueError as exc:
            raise ValueError(f"{context}: código de domínio inválido: {part!r}") from exc
    return validate_domain_classes(codes, context=context)


def _parse_supported_classes(
    text: str | None, *, context: str,
) -> tuple[int, ...] | None:
    if text is None:
        return None
    from .vegetation_mask import validate_domain_classes

    parts = [part.strip() for part in str(text).split(",") if part.strip()]
    codes: list[int] = []
    for part in parts:
        try:
            codes.append(int(part))
        except ValueError as exc:
            raise ValueError(f"{context}: código de suporte inválido: {part!r}") from exc
    return validate_domain_classes(codes, context=context, allow_empty=True)


def _load_contract_optional(path: str | None) -> dict | None:
    if not path:
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _cmd_list(_: argparse.Namespace) -> int:
    status = credentials.status()
    for spec in catalog.DATASETS:
        print(f"{spec.id:10s} {spec.name:38s} conta: {spec.account}")
        print(f"           doc: {spec.doc}")
    print("\nCredenciais:")
    print(json.dumps(status, indent=2, ensure_ascii=False))
    return 0


def _cmd_s2(args: argparse.Namespace) -> int:
    from .datasets.s2 import fetch_window

    result = fetch_window(
        args.lon, args.lat, args.start, args.end, args.out,
        size=args.size, max_cloud=args.max_cloud,
    )
    print(json.dumps({k: v for k, v in result.items() if k not in {"candidates", "bands"}}, indent=2))
    return 0


def _cmd_s2_composite(args: argparse.Namespace) -> int:
    from .datasets.s2 import fetch_composite

    result = fetch_composite(
        args.lon, args.lat, args.start, args.end, args.out,
        size=args.size, max_items=args.max_items, max_cloud=args.max_cloud,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "items"}, indent=2))
    return 0


def _cmd_era5_bbox(args: argparse.Namespace) -> int:
    from .datasets.era5 import fetch_era5_bbox

    print(json.dumps(fetch_era5_bbox(args.west, args.south, args.east, args.north,
                                     args.start_year, args.end_year, args.out), indent=2))
    return 0


def _cmd_sites_fetch(args: argparse.Namespace) -> int:
    from .datasets.sites import fetch_site_windows

    result = fetch_site_windows(
        args.csv, args.out_dir, args.start, args.end,
        bioma=args.bioma, size=args.size, max_cloud=args.max_cloud,
    )
    print(json.dumps(result, indent=2))
    return 0


def _cmd_field_table(args: argparse.Namespace) -> int:
    from .features import build_field_table

    print(json.dumps(build_field_table(
        args.sites, args.work_root, args.era5, args.mapbiomas_dir, args.out,
        bioma=args.bioma, half_m=args.half_m), indent=2))
    return 0


def _cmd_landsat(args: argparse.Namespace) -> int:
    from .datasets.landsat import fetch_landsat_window

    result = fetch_landsat_window(args.lon, args.lat, args.date, args.out,
                                  half_m=args.half_m, days=args.days,
                                  max_items=args.max_items)
    print(json.dumps({k: v for k, v in result.items() if k != "items"}, indent=2))
    return 0


def _cmd_landsat_sites(args: argparse.Namespace) -> int:
    from .datasets.landsat import fetch_landsat_sites

    result = fetch_landsat_sites(args.sites, args.out_dir, bioma=args.bioma,
                                 years=(args.year_start, args.year_end),
                                 half_m=args.half_m, days=args.days,
                                 max_items=args.max_items, dem_half=args.dem_half)
    print(json.dumps({k: v for k, v in result.items() if k != "failures"}, indent=2))
    return 0


def _cmd_landsat_field_table(args: argparse.Namespace) -> int:
    from .features import build_landsat_field_table

    print(json.dumps(build_landsat_field_table(
        args.sites, args.work_root, args.era5, args.mapbiomas_dir, args.out,
        bioma=args.bioma, half_m=args.half_m), indent=2))
    return 0


def _cmd_region_cv(args: argparse.Namespace) -> int:
    from .modeling import run_region_cv

    result = run_region_cv(args.csv, args.out_dir, calib_frac=args.calib_frac,
                           calib_mode=args.calib_mode, cell_px=args.cell_px)
    print(json.dumps({k: v for k, v in result.items() if k != "features"}, indent=2))
    return 0


def _cmd_region_conformal(args: argparse.Namespace) -> int:
    from .modeling import run_region_conformal

    result = run_region_conformal(args.csv, args.out_dir, calib_frac=args.calib_frac,
                                  conformal_frac=args.conformal_frac,
                                  cell_px=args.cell_px)
    print(json.dumps({k: v for k, v in result.items() if k != "features"}, indent=2))
    return 0


def _cmd_annual_map(args: argparse.Namespace) -> int:
    from .inference.map import predict_map

    threshold = None if args.no_ndfi_mask else args.ndfi_threshold
    params = {}
    if getattr(args, "retention_r_min", None) is not None:
        params["r_min"] = args.retention_r_min
    if getattr(args, "retention_alpha", None) is not None:
        params["alpha"] = args.retention_alpha
    params = params or None
    if args.resolution == 30:
        from .inference.map import predict_map_30m
        info = predict_map_30m(args.model, args.s2, args.dem, args.era5,
                               args.mapbiomas_dir, args.year, args.out,
                               training_csv=args.training_csv, residual_csv=args.residuals,
                               ndfi_threshold=threshold, ndfi_raster=args.ndfi_raster,
                               mask_degraded=args.mask_degraded, degradation_params=params,
                               era5_climatology=args.era5_climatology,
                               era5_clim_years=args.era5_clim_years,
                               era5_include_precip=args.era5_include_precip,
                               merge_nc=args.merge_nc,
                               merge_causal_years=args.merge_causal_years,
                               allow_legacy_contract=args.allow_legacy_contract,
                               landsat_tif=getattr(args, "landsat_tif", None))
    else:
        info = predict_map(args.model, args.s2, args.dem, args.era5, args.mapbiomas_dir,
                           args.year, args.out, block=args.block, ndfi_threshold=threshold,
                           ndfi_raster=args.ndfi_raster, mask_degraded=args.mask_degraded,
                           degradation_params=params,
                           era5_climatology=args.era5_climatology,
                           era5_clim_years=args.era5_clim_years,
                           era5_include_precip=args.era5_include_precip,
                           merge_nc=args.merge_nc,
                           merge_causal_years=args.merge_causal_years,
                           allow_legacy_contract=args.allow_legacy_contract,
                           landsat_tif=getattr(args, "landsat_tif", None))
    _warn_if_diagnostic(info)
    print(json.dumps(info, indent=2))
    return 0


def _cmd_map_intervals(args: argparse.Namespace) -> int:
    from .inference.map import add_intervals

    print(json.dumps(add_intervals(args.map, args.residuals, args.out), indent=2))
    return 0


def _cmd_mrv_check(args: argparse.Namespace) -> int:
    from .mrv import check_predictions

    domain = (_parse_domain_classes(args.domain_classes, context="mrv-check")
              if getattr(args, "domain_classes", None) is not None else None)
    contract = _load_contract_optional(getattr(args, "contract", None))
    result = check_predictions(
        args.csv, args.out, value_col=args.value_col,
        class_col=args.class_col, aoa_col=args.aoa_col,
        lo_col=args.lo_col, hi_col=args.hi_col, obs_col=args.obs_col,
        domain_classes=domain, contract=contract,
        allow_legacy_contract=getattr(args, "allow_legacy_contract", False),
    )
    if getattr(args, "map_raster", None):
        from .qa import qa_raster_map

        result["raster_qa"] = qa_raster_map(
            args.map_raster, class_raster=getattr(args, "map_class_raster", None),
        )
    print(json.dumps(result, indent=2))
    return 0


def _cmd_polygon_stats(args: argparse.Namespace) -> int:
    from .polygon import polygon_stats

    result = polygon_stats(args.csv, args.out, filter_col=args.filter_col,
                            filter_value=args.filter_value, value_col=args.value_col,
                            class_col=args.class_col, block_px=args.block_px,
                            n_boot=args.n_boot)
    print(json.dumps(result, indent=2))
    return 0


def _load_inventory_frame(args: argparse.Namespace):
    from .inventory.adapters import (
        load_ceda_manaus,
        load_gedi_l4a,
        load_ifn_panel,
        load_ornl_directory,
        load_plos2018,
    )

    if args.source == "plos2018":
        return load_plos2018(args.path, usage=args.usage)
    if args.source == "ifn":
        return load_ifn_panel(args.path, equation=args.equation, usage=args.usage,
                              max_rows=args.max_rows)
    if args.source == "ornl":
        return load_ornl_directory(args.path, usage=args.usage, coords_path=args.coords,
                                   limit=args.limit)
    if args.source == "gedi":
        return load_gedi_l4a(args.path, usage=args.usage, max_rows=args.max_rows)
    if args.source == "ceda":
        return load_ceda_manaus(args.path, usage=args.usage)
    raise ValueError(f"fonte desconhecida: {args.source}")


def _cmd_inventory(args: argparse.Namespace) -> int:
    from .inventory.schema import validate_observations, write_observations

    frame = _load_inventory_frame(args)
    report = validate_observations(frame)
    out = write_observations(frame, args.out)
    summary = {
        "source": args.source,
        "rows": int(len(frame)),
        "out": str(out),
        "errors": report["errors"],
        "warnings": report["warnings"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def _cmd_inventory_store(args: argparse.Namespace) -> int:
    from .inventory.store import ObservationStore

    frame = _load_inventory_frame(args)
    store = ObservationStore(args.store)
    license = str(frame["license"].dropna().iloc[0]) if len(frame) and frame["license"].notna().any() else ""
    result = store.ingest(frame, source_path=args.path, license=license,
                          notes=args.notes, force=args.force)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_prepare(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .feature_prep import prepare_static_features
    from .feature_store import FeatureStore

    store = FeatureStore(Path(args.root) / args.area)
    result = prepare_static_features(
        store, mapbiomas_dir=args.mapbiomas_dir, biome=args.biome, limit=args.limit,
        size=args.size, half_m=args.half_m, history_start=args.history_start,
        work_dir=args.work_dir, dry_run=args.dry_run,
        default_year=args.default_year, force=args.force, max_cloud=args.max_cloud,
        jobs=args.jobs,
        ids=[s.strip() for s in args.ids.split(",") if s.strip()] if args.ids else None,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_era5(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .feature_prep import build_era5_layer
    from .feature_store import FeatureStore

    store = FeatureStore(Path(args.root) / args.area)
    result = build_era5_layer(
        store, args.era5, climatology=args.climatology, clim_years=args.clim_years,
        reference_month=args.reference_month, include_precip=args.include_precip,
        force=args.force, biome=args.biome, limit=args.limit,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_climate(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .feature_prep import build_climate_layer
    from .feature_store import FeatureStore

    store = FeatureStore(Path(args.root) / args.area)
    result = build_climate_layer(
        store, args.nc, args.cache, start_year=args.start_year,
        end_year=args.end_year, causal_years=args.causal_years,
        force=args.force, biome=args.biome, limit=args.limit,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_mbtraj(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .feature_prep import build_mb_traj_layer
    from .feature_store import FeatureStore

    store = FeatureStore(Path(args.root) / args.area)
    result = build_mb_traj_layer(
        store, args.mapbiomas_dir, start_year=args.start_year,
        force=args.force, biome=args.biome, limit=args.limit,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_classqc(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .feature_prep import build_class_qc_layer
    from .feature_store import FeatureStore

    store = FeatureStore(Path(args.root) / args.area)
    result = build_class_qc_layer(
        store, args.mapbiomas_dir, half_m=args.half_m, force=args.force,
        biome=args.biome, limit=args.limit,
        only_with_layer=args.only_with_layer,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_ifn_enrich(args: argparse.Namespace) -> int:
    from .enrich_ifn import build_ifn_enrichment

    report = build_ifn_enrichment(
        args.panel, args.uf_dir, args.correspondence, args.out_dir,
        equation=args.equation, usage=args.usage,
        spatial_support=args.spatial_support,
        municipalities_path=args.municipalities,
        ibge_vegetation_path=args.ibge_vegetation,
        mapbiomas_pattern=args.mapbiomas_pattern,
        mapbiomas_correspondence_path=args.mapbiomas_correspondence,
        ibge_version=args.ibge_version,
        max_units=args.max_units,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_ifn_validate(args: argparse.Namespace) -> int:
    from .enrich_ifn import validate_correspondence

    report = validate_correspondence(
        args.points, args.ibge_vegetation, args.correspondence, args.out_dir,
        tipologia_col=args.tipologia_col, source_col=args.source_col,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_ifn_export(args: argparse.Namespace) -> int:
    from .enrich_ifn import export_ifn_spatial

    report = export_ifn_spatial(args.enriched, args.out, crs=args.crs)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_target_consolidate(args: argparse.Namespace) -> int:
    from .targets import consolidate_target

    biomes = (
        [b.strip() for b in args.biomes.split(",") if b.strip()]
        if args.biomes else None
    )
    report = consolidate_target(
        args.gpkg, args.out_csv,
        gpkg_path=args.out_gpkg, manifest_path=args.manifest,
        source=args.source, source_version=args.source_version,
        plausibility_max=args.max_plausible, biomes=biomes,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_catalog(args: argparse.Namespace) -> int:
    from .feature_catalog import load_catalog, select_features, summarize

    groups = (
        [g.strip() for g in args.groups.split(",") if g.strip()]
        if args.groups else None
    )
    catalog = load_catalog(args.catalog)
    selected = select_features(
        catalog, groups=groups, max_priority=args.max_priority,
        include_experimental=args.include_experimental,
    )
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        selected.to_csv(out, index=False, encoding="utf-8")
    print(json.dumps(summarize(
        catalog, selected, include_experimental=args.include_experimental,
    ), indent=2, ensure_ascii=False))
    return 0


def _cmd_target_observations(args: argparse.Namespace) -> int:
    import pandas as pd

    from .target_observations import (
        sample_target, target_to_observations, write_observations,
    )

    target = pd.read_csv(args.target_csv)
    if args.sample:
        by = tuple(b.strip() for b in args.by.split(",") if b.strip())
        target = sample_target(
            target, args.sample, tier=args.tier, seed=args.seed,
            min_per_stratum=args.min_per_stratum, by=by,
        )
    observations = target_to_observations(target)
    report = write_observations(
        observations, args.out, report_path=args.manifest,
        params={
            "target_csv": args.target_csv,
            "sample": args.sample,
            "tier": args.tier,
            "seed": args.seed,
            "min_per_stratum": args.min_per_stratum,
            "by": args.by,
        },
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_field_validation(args: argparse.Namespace) -> int:
    from .field_validation import run_field_validation

    report = run_field_validation(
        args.trees, args.out,
        equation=args.equation, plot_col=args.plot_col,
        dap_col=args.dap_col, dap_unit=args.dap_unit,
        height_col=args.height_col, wd_col=args.wd_col,
        area_col=args.area_col, date_col=args.date_col,
        lon_col=args.lon_col, lat_col=args.lat_col,
        coord_decimals=args.coord_decimals,
        min_dap_cm=args.min_dap_cm,
        predictions=args.predictions, pred_id_col=args.pred_id_col,
        pred_col=args.pred_col,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_harmonization_audit(args: argparse.Namespace) -> int:
    from .harmonization import audit_sources, load_source_schema

    frame = load_source_schema(args.schema)
    report = audit_sources(frame)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        report["out"] = str(out)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_validation_base(args: argparse.Namespace) -> int:
    from .validation_base import build_validation_base

    report = build_validation_base(
        plos=args.plos, ceda=args.ceda,
        ornl_agb=args.ornl_agb, ornl_coords=args.ornl_coords,
        maraca_location=args.maraca_location,
        maraca_biomass=args.maraca_biomass,
        maraca_min_plots=args.maraca_min_plots,
        map_year=args.map_year, out_dir=args.out_dir,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_ceos_check(args: argparse.Namespace) -> int:
    import pandas as pd

    from .validation.ceos import ceos_metrics, criteria_table, screen_reference_plots

    reference = pd.read_csv(args.reference)
    screened = screen_reference_plots(
        reference, map_year=args.map_year, plot_col=args.plot_col,
        min_area_ha=args.min_area,
        max_temporal_lag_years=args.max_lag,
        max_location_accuracy_m=args.max_accuracy,
        min_coord_decimals=args.min_decimals,
        require_independent=not args.allow_dependent,
        min_distance_to_training_km=args.min_distance_km,
    )
    report = {
        "reference": args.reference,
        "map_year": args.map_year,
        "n": int(len(screened)),
        "criteria_origins": criteria_table(),
        "levels": {
            str(k): int(v) for k, v in screened["ceos_level"].value_counts().items()
        },
        "criteria_pass": {
            column: int(screened[column].sum())
            for column in screened.columns if column.startswith("criterion_")
        },
        "project_criteria_pass": {
            column: int(screened[column].sum())
            for column in screened.columns
            if column.startswith("project_criterion_")
        },
        "n_fail_distribution": {
            str(int(k)): int(v)
            for k, v in screened["n_fail"].value_counts().sort_index().items()
        },
        "project_n_fail_distribution": {
            str(int(k)): int(v)
            for k, v in screened["project_n_fail"].value_counts().sort_index().items()
        },
        "scope_note": (
            "criterion_* = triagem CEOS; project_criterion_* = critério do "
            "projeto. >=30 parcelas independentes para G2 é critério do projeto, "
            "não requisito numérico do CEOS."
        ),
    }
    if args.predictions:
        pred = pd.read_csv(args.predictions)
        if "plot_id" not in pred.columns or args.pred_col not in pred.columns:
            raise ValueError("predicoes exigem 'plot_id' e a coluna de predicao")
        merged = screened.merge(pred, on="plot_id", how="inner")
        lower = merged[args.lo_col] if args.lo_col and args.lo_col in merged else None
        upper = merged[args.hi_col] if args.hi_col and args.hi_col in merged else None
        report["metrics"] = ceos_metrics(
            merged["agb_mg_ha"], merged[args.pred_col],
            lower=lower, upper=upper,
        )
        report["n_matched"] = int(len(merged))

    ceos_candidates = int((screened["ceos_level"] == "full").sum())
    project_ready = int(
        ((screened["ceos_level"] == "full")
         & (screened["project_n_fail"] == 0)).sum()
    )
    report["g2_project_hint"] = (
        "candidato a G2: >=30 parcelas full no CEOS e independentes/buffer "
        "(critério do projeto)"
        if project_ready >= 30 else
        f"G2 não atendido: {project_ready} parcelas full+projeto "
        f"(de {ceos_candidates} full no CEOS); exige >=30 (critério do projeto)"
    )
    # Alias de retrocompatibilidade: mantido para consumidores antigos, com o
    # texto corrigido (nao atribui >=30 parcelas ao CEOS).
    report["ceos_stage_hint"] = report["g2_project_hint"] + (
        " [alias de compatibilidade; ver g2_project_hint]"
    )
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        screened.to_csv(out, index=False, encoding="utf-8")
        report["screened_out"] = str(out)
        report_path = out.with_suffix(".json")
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        report["report"] = str(report_path)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_features_observations(args: argparse.Namespace) -> int:
    from .observation_features import build_observation_features

    result = build_observation_features(
        args.observations, args.out,
        optical_dir=args.optical_dir, optical_pattern=args.optical_pattern,
        optical_path=args.optical_path, dem_dir=args.dem_dir,
        dem_pattern=args.dem_pattern, dem_path=args.dem_path,
        s1_dir=args.s1_dir, s1_pattern=args.s1_pattern, s1_path=args.s1_path,
        era5_path=args.era5, mapbiomas_dir=args.mapbiomas_dir,
        half_m=args.half_m, texture=args.texture,
        history=not args.no_history,
        history_start=args.history_start, history_end=args.history_end,
        fallback_year=args.fallback_year, max_rows=args.max_rows,
        fitofisionomia_vector=args.fitofisionomia_vector,
        fitofisionomia_attribute=args.fitofisionomia_attribute,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "features"},
                     indent=2, ensure_ascii=False))
    return 0


def _cmd_train_field(args: argparse.Namespace) -> int:
    from .training.field import train_field_model

    import sys as _sys

    result = train_field_model(
        args.csv, args.out_dir, target=args.target,
        biome=args.biome,
        block_size_m=args.block_size_m, buffer_m=args.buffer_m,
        n_estimators=args.trees, min_samples_leaf=args.min_samples_leaf,
        min_test=args.min_test, max_folds=args.max_folds, seed=args.seed,
        conformal_coverage=args.conformal_coverage,
        algorithm=args.algorithm,
        use_categoricals=not args.no_categoricals,
        allow_woody_fallback=getattr(args, "allow_woody_fallback", False),
        command=" ".join(_sys.argv),
        domain_classes=_parse_domain_classes(
            args.domain_classes, context="train-field",
        ),
    )
    print(json.dumps({k: v for k, v in result.items()
                      if k not in {"features", "importance", "by_fold"}},
                     indent=2, ensure_ascii=False))
    return 0


def _cmd_predict_field(args: argparse.Namespace) -> int:
    from .training.inference import predict_field_model

    result = predict_field_model(
        args.model, args.csv, args.out, target_col=args.target,
        allow_legacy_contract=args.allow_legacy_contract,
        contract_path=getattr(args, "contract", None),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_model_register(args: argparse.Namespace) -> int:
    from .model_registry import register_model

    result = register_model(args.metrics, args.registry, model_id=args.model_id,
                            family=args.family, status=args.status, notes=args.notes)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_model_list(args: argparse.Namespace) -> int:
    from .model_registry import list_models

    table = list_models(args.registry, family=args.family)
    print(table.to_json(orient="records", indent=2, force_ascii=False))
    return 0


def _cmd_model_compare(args: argparse.Namespace) -> int:
    from .model_registry import compare_models

    table = compare_models(args.registry, metric=args.metric, family=args.family)
    print(table.to_json(orient="records", indent=2, force_ascii=False))
    return 0


def _cmd_model_promote(args: argparse.Namespace) -> int:
    from .model_registry import promote_model

    result = promote_model(
        args.registry, args.model_id, reason=args.reason,
        evidence_path=args.evidence, approved_by=args.approved_by,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_fitofisionomia_reconcile(args: argparse.Namespace) -> int:
    from .stratification import compare_fitofisionomia_mapbiomas

    classes = _parse_domain_classes(args.classes, context="fitofisionomia-reconcile")
    result = compare_fitofisionomia_mapbiomas(
        args.fit_raster, args.mapbiomas_raster, args.codes,
        mapbiomas_classes=classes, out_csv=args.out,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "rows"},
                     indent=2, ensure_ascii=False))
    return 0


def _cmd_fitofisionomia_reclassify(args: argparse.Namespace) -> int:
    from .stratification import reclassify_code_table

    result = reclassify_code_table(args.codes, args.out)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_fitofisionomia(args: argparse.Namespace) -> int:
    from .stratification import rasterize_fitofisionomia

    result = rasterize_fitofisionomia(
        args.vector, args.template, args.out, attribute=args.attribute,
        all_touched=args.all_touched,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_polygon(args: argparse.Namespace) -> int:
    from .aggregation.polygon import polygon_raster_stats

    domain = (_parse_domain_classes(args.domain_classes, context="polygon")
              if getattr(args, "domain_classes", None) is not None else None)
    supported = (_parse_supported_classes(
        getattr(args, "supported_classes", None), context="polygon")
        if getattr(args, "supported_classes", None) is not None else None)
    contract = _load_contract_optional(getattr(args, "contract", None))
    result = polygon_raster_stats(
        args.raster,
        args.input,
        value_band=args.value_band,
        class_band=args.class_band,
        fitofisionomia_band=args.fitofisionomia_band,
        aoa_band=args.aoa_band,
        degraded_band=args.degraded_band,
        uncertainty_band=getattr(args, "uncertainty_band", None),
        model_uncertainty_band=getattr(args, "model_uncertainty_band", None),
        uncertainty_raster=getattr(args, "uncertainty_raster", None),
        model_uncertainty_raster=getattr(args, "model_uncertainty_raster", None),
        sampling_uncertainty_mg_ha=getattr(args, "sampling_uncertainty", None),
        fitofisionomia_substitute=getattr(args, "fitofisionomia_substitute", None),
        class_raster=args.class_raster,
        fitofisionomia_raster=args.fitofisionomia_raster,
        aoa_raster=args.aoa_raster,
        domain_classes=domain,
        contract=contract,
        supported_classes=supported,
        allow_legacy_contract=getattr(args, "allow_legacy_contract", False),
        require_domain=not args.allow_outside_domain,
        require_aoa=args.require_aoa,
        block_size_m=args.block_size_m,
        chunk_rows=args.chunk_rows,
        n_boot=args.n_boot,
        fitofisionomia_codes=args.fitofisionomia_codes,
        fitofisionomia_groups=(tuple(x.strip() for x in args.fitofisionomia_groups.split(",")
                                     if x.strip())
                               if args.fitofisionomia_groups else None),
        year=args.year,
        out=args.out,
    )
    _warn_if_diagnostic(result)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_region_aoa(args: argparse.Namespace) -> int:
    from .modeling import run_region_aoa

    result = run_region_aoa(args.csv, args.out_dir, calib_frac=args.calib_frac,
                            cell_px=args.cell_px)
    print(json.dumps({k: v for k, v in result.items() if k != "features"}, indent=2))
    return 0


def _cmd_field_baseline(args: argparse.Namespace) -> int:
    from .modeling import run_field_baseline

    result = run_field_baseline(args.csv, args.out_dir, block_deg=args.block_deg,
                                n_estimators=args.trees)
    print(json.dumps({k: v for k, v in result.items() if k != "importance"}, indent=2))
    return 0


def _cmd_s2_annual(args: argparse.Namespace) -> int:
    from .datasets.s2 import fetch_annual

    result = fetch_annual(args.lon, args.lat, args.year, args.out,
                          size=args.size, max_items=args.max_items,
                          max_cloud=args.max_cloud)
    print(json.dumps({k: v for k, v in result.items() if k != "items"}, indent=2))
    return 0


def _cmd_s2_ndfi(args: argparse.Namespace) -> int:
    from .datasets.ndfi_multitemporal import fetch_ndfi

    result = fetch_ndfi(args.lon, args.lat, args.year, args.out,
                        start=args.start, end=args.end, size=args.size,
                        max_items=args.max_items, max_cloud=args.max_cloud,
                        stat=args.stat, min_obs=args.min_obs)
    print(json.dumps({k: v for k, v in result.items() if k != "items"}, indent=2))
    return 0


def _cmd_merge_features(args: argparse.Namespace) -> int:
    import pandas as pd

    from .datasets.merge import build_precip_cache

    points = pd.read_csv(args.points)
    dry = tuple(int(x) for x in args.dry_months.split(",") if x.strip())
    baseline = tuple(int(x) for x in args.baseline.split(","))
    table = build_precip_cache(
        args.nc, points, args.out, dry_months=dry, baseline=baseline,
        start_year=args.start_year, end_year=args.end_year,
    )
    print(json.dumps({"rows": int(len(table)),
                      "points": int(table["observation_id"].nunique()),
                      "out": args.out}, indent=2))
    return 0


def _cmd_merge_multiyear(args: argparse.Namespace) -> int:
    import pandas as pd

    from .datasets.merge import add_multi_year_features

    annual = pd.read_csv(args.input)
    windows = tuple(int(x) for x in args.windows.split(",") if x.strip())
    out = add_multi_year_features(annual, windows=windows)
    out.to_csv(args.out, index=False, encoding="utf-8")
    print(json.dumps({"rows": int(len(out)), "windows": list(windows),
                      "out": args.out}, indent=2))
    return 0


def _cmd_ceda(args: argparse.Namespace) -> int:
    from .datasets.ceda import fetch_ceda_manaus

    result = fetch_ceda_manaus(args.out_dir, download=not args.no_download)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_ornl_plots(args: argparse.Namespace) -> int:
    from .datasets.ornl import fetch_ornl_plot_companions

    result = fetch_ornl_plot_companions(args.out_dir)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_ornl_coords(args: argparse.Namespace) -> int:
    from .datasets.ornl import build_ornl_site_coords

    result = build_ornl_site_coords(args.plots_dir, args.out)
    print(json.dumps({k: v for k, v in result.items() if k != "rows"},
                     indent=2, ensure_ascii=False))
    return 0


def _cmd_ibge(args: argparse.Namespace) -> int:
    from .datasets.ibge import fetch_ibge_vegetacao

    result = fetch_ibge_vegetacao(
        args.out_dir,
        version=args.version,
        include_points=args.include_points,
        include_tables=not args.no_tables,
        download=not args.no_download,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_s1(args: argparse.Namespace) -> int:
    from .datasets.s1 import fetch_s1

    result = fetch_s1(args.lon, args.lat, args.start, args.end, args.out,
                      size=args.size, max_items=args.max_items)
    print(json.dumps({k: v for k, v in result.items() if k != "items"}, indent=2))
    return 0


def _cmd_dem(args: argparse.Namespace) -> int:
    from .datasets.dem import fetch_dem

    print(json.dumps(fetch_dem(args.lon, args.lat, args.out, half=args.half), indent=2))
    return 0


def _cmd_era5(args: argparse.Namespace) -> int:
    from .datasets.era5 import fetch_era5

    result = fetch_era5(args.lon, args.lat, args.start_year, args.end_year, args.out, pad=args.pad)
    print(json.dumps({k: v for k, v in result.items() if k != "request"}, indent=2))
    return 0


def _cmd_gedi(args: argparse.Namespace) -> int:
    from .datasets.gedi import fetch_gedi

    bbox = (args.west, args.south, args.east, args.north)
    result = fetch_gedi(
        bbox, args.start, args.end, args.out, args.work_dir,
        version=args.version, max_granules=args.max_granules,
        min_sensitivity=args.min_sensitivity,
    )
    print(json.dumps(result, indent=2))
    return 0


def _cmd_train_table(args: argparse.Namespace) -> int:
    from .features import build_training_table

    summary = build_training_table(
        args.gedi, args.s2, args.dem, args.era5, args.mapbiomas_dir, args.out,
        bioma=args.bioma, s1_path=args.s1, history=args.history,
    )
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_baseline(args: argparse.Namespace) -> int:
    from .modeling import run_baseline

    result = run_baseline(args.csv, args.out_dir, n_splits=args.folds,
                          block_px=args.block_px, n_estimators=args.trees,
                          cell_px=args.cell_px, min_shots=args.min_shots,
                          group_col=args.group_col)
    print(json.dumps({k: v for k, v in result.items() if k != "importance"}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="biomass", description="Aquisicao de dados abertos")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="lista datasets e status das credenciais").set_defaults(func=_cmd_list)

    s2 = sub.add_parser("s2", help="janela Sentinel-2 L2A")
    s2.add_argument("--lon", type=float, required=True)
    s2.add_argument("--lat", type=float, required=True)
    s2.add_argument("--start", required=True)
    s2.add_argument("--end", required=True)
    s2.add_argument("--out", required=True)
    s2.add_argument("--size", type=int, default=1600)
    s2.add_argument("--max-cloud", type=float, default=20.0)
    s2.set_defaults(func=_cmd_s2)

    s2c = sub.add_parser("s2-composite", help="mediana multi-data de S2")
    s2c.add_argument("--lon", type=float, required=True)
    s2c.add_argument("--lat", type=float, required=True)
    s2c.add_argument("--start", required=True)
    s2c.add_argument("--end", required=True)
    s2c.add_argument("--out", required=True)
    s2c.add_argument("--size", type=int, default=1600)
    s2c.add_argument("--max-items", type=int, default=10)
    s2c.add_argument("--max-cloud", type=float, default=30.0)
    s2c.set_defaults(func=_cmd_s2_composite)

    s1 = sub.add_parser("s1", help="Sentinel-1 RTC (mediana, sem conta)")
    s1.add_argument("--lon", type=float, required=True)
    s1.add_argument("--lat", type=float, required=True)
    s1.add_argument("--start", required=True)
    s1.add_argument("--end", required=True)
    s1.add_argument("--out", required=True)
    s1.add_argument("--size", type=int, default=1600)
    s1.add_argument("--max-items", type=int, default=8)
    s1.set_defaults(func=_cmd_s1)

    s2a = sub.add_parser("s2-annual", help="composto anual S2 + fenologia")
    s2a.add_argument("--lon", type=float, required=True)
    s2a.add_argument("--lat", type=float, required=True)
    s2a.add_argument("--year", type=int, required=True)
    s2a.add_argument("--out", required=True)
    s2a.add_argument("--size", type=int, default=1600)
    s2a.add_argument("--max-items", type=int, default=30)
    s2a.add_argument("--max-cloud", type=float, default=40.0)
    s2a.set_defaults(func=_cmd_s2_annual)

    snd = sub.add_parser("s2-ndfi", help="NDFI multi-temporal (SMA por cena + reducao)")
    snd.add_argument("--lon", type=float, required=True)
    snd.add_argument("--lat", type=float, required=True)
    snd.add_argument("--year", type=int, required=True)
    snd.add_argument("--out", required=True)
    snd.add_argument("--start", default=None, help="default: {year}-06-01")
    snd.add_argument("--end", default=None, help="default: {year}-10-31")
    snd.add_argument("--size", type=int, default=128)
    snd.add_argument("--max-items", type=int, default=20)
    snd.add_argument("--max-cloud", type=float, default=60.0)
    snd.add_argument("--stat", default="median", choices=["p10", "median", "min"],
                     help="reducao multi-temporal; median e o mais robusto (p10 super-exclui)")
    snd.add_argument("--min-obs", type=int, default=2)
    snd.set_defaults(func=_cmd_s2_ndfi)

    mfeat = sub.add_parser("merge-features", help="features de chuva do MERGE por ponto/ano")
    mfeat.add_argument("--nc", required=True, help="NetCDF MERGE/CPTEC")
    mfeat.add_argument("--points", required=True, help="CSV com observation_id,lon,lat")
    mfeat.add_argument("--out", required=True, help="CSV de cache (idempotente)")
    mfeat.add_argument("--start-year", type=int, default=2000)
    mfeat.add_argument("--end-year", type=int, default=2025)
    mfeat.add_argument("--dry-months", default="6,7,8,9,10")
    mfeat.add_argument("--baseline", default="2000,2020")
    mfeat.set_defaults(func=_cmd_merge_features)

    mmy = sub.add_parser("merge-multiyear", help="features multi-ano do cache anual MERGE")
    mmy.add_argument("--input", required=True)
    mmy.add_argument("--out", required=True)
    mmy.add_argument("--windows", default="3,5")
    mmy.set_defaults(func=_cmd_merge_multiyear)

    ceda = sub.add_parser("ceda-manaus", help="parcelas AGB CEDA/NCEO Manaus 2014")
    ceda.add_argument("--out-dir", required=True)
    ceda.add_argument("--no-download", action="store_true")
    ceda.set_defaults(func=_cmd_ceda)

    oplots = sub.add_parser("ornl-plots", help="baixa shapefiles de transectos do ORNL")
    oplots.add_argument("--out-dir", required=True)
    oplots.set_defaults(func=_cmd_ornl_plots)

    ocoords = sub.add_parser("ornl-coords", help="extrai centroides de sitios ORNL")
    ocoords.add_argument("--plots-dir", required=True)
    ocoords.add_argument("--out", required=True)
    ocoords.set_defaults(func=_cmd_ornl_coords)

    ibge = sub.add_parser("ibge-vegetacao", help="vegetacao IBGE 1:250.000 (areas/tabelas)")
    ibge.add_argument("--out-dir", required=True)
    ibge.add_argument("--version", default="2026")
    ibge.add_argument("--include-points", action="store_true")
    ibge.add_argument("--no-tables", action="store_true")
    ibge.add_argument("--no-download", action="store_true")
    ibge.set_defaults(func=_cmd_ibge)

    dem = sub.add_parser("dem", help="DEM Copernicus GLO-30")
    dem.add_argument("--lon", type=float, required=True)
    dem.add_argument("--lat", type=float, required=True)
    dem.add_argument("--out", required=True)
    dem.add_argument("--half", type=float, default=0.08)
    dem.set_defaults(func=_cmd_dem)

    era5 = sub.add_parser("era5", help="ERA5-Land mensal")
    era5.add_argument("--lon", type=float, required=True)
    era5.add_argument("--lat", type=float, required=True)
    era5.add_argument("--start-year", type=int, required=True)
    era5.add_argument("--end-year", type=int, required=True)
    era5.add_argument("--out", required=True)
    era5.add_argument("--pad", type=float, default=0.1)
    era5.set_defaults(func=_cmd_era5)

    era5b = sub.add_parser("era5-bbox", help="ERA5-Land mensal para um retangulo")
    era5b.add_argument("--west", type=float, required=True)
    era5b.add_argument("--south", type=float, required=True)
    era5b.add_argument("--east", type=float, required=True)
    era5b.add_argument("--north", type=float, required=True)
    era5b.add_argument("--start-year", type=int, required=True)
    era5b.add_argument("--end-year", type=int, required=True)
    era5b.add_argument("--out", required=True)
    era5b.set_defaults(func=_cmd_era5_bbox)

    sites = sub.add_parser("sites-fetch", help="janelas S2/DEM em sitios de campo")
    sites.add_argument("--csv", required=True)
    sites.add_argument("--out-dir", required=True)
    sites.add_argument("--start", required=True)
    sites.add_argument("--end", required=True)
    sites.add_argument("--bioma", default="Cerrado")
    sites.add_argument("--size", type=int, default=400)
    sites.add_argument("--max-cloud", type=float, default=25.0)
    sites.set_defaults(func=_cmd_sites_fetch)

    gedi = sub.add_parser("gedi", help="GEDI L4A: footprints validos no bbox")
    gedi.add_argument("--west", type=float, required=True)
    gedi.add_argument("--south", type=float, required=True)
    gedi.add_argument("--east", type=float, required=True)
    gedi.add_argument("--north", type=float, required=True)
    gedi.add_argument("--start", required=True)
    gedi.add_argument("--end", required=True)
    gedi.add_argument("--out", required=True)
    gedi.add_argument("--work-dir", required=True)
    gedi.add_argument("--version", choices=["V2_1", "V3"], default="V2_1")
    gedi.add_argument("--max-granules", type=int, default=None)
    gedi.add_argument("--min-sensitivity", type=float, default=0.9)
    gedi.set_defaults(func=_cmd_gedi)

    table = sub.add_parser("train-table", help="tabela de treino (GEDI x features)")
    table.add_argument("--gedi", required=True)
    table.add_argument("--s2", required=True)
    table.add_argument("--dem", required=True)
    table.add_argument("--era5", required=True)
    table.add_argument("--mapbiomas-dir", required=True)
    table.add_argument("--out", required=True)
    table.add_argument("--bioma", choices=["amazonia", "cerrado"], required=True)
    table.add_argument("--s1", default=None, help="opcional: composite Sentinel-1 RTC")
    table.add_argument("--history", action="store_true", help="features de historico MapBiomas")
    table.set_defaults(func=_cmd_train_table)

    baseline = sub.add_parser("baseline", help="RandomForest com CV por blocos espaciais")
    baseline.add_argument("--csv", required=True)
    baseline.add_argument("--out-dir", required=True)
    baseline.add_argument("--folds", type=int, default=5)
    baseline.add_argument("--block-px", type=int, default=167)
    baseline.add_argument("--trees", type=int, default=400)
    baseline.add_argument("--cell-px", type=int, default=None,
                          help="agrega footprints em celulas (33 px ~ 1 km)")
    baseline.add_argument("--min-shots", type=int, default=3)
    baseline.add_argument("--group-col", default=None, help="agrupa folds (ex.: box)")
    baseline.set_defaults(func=_cmd_baseline)

    ftable = sub.add_parser("field-table", help="tabela de features em sitios de campo")
    ftable.add_argument("--sites", required=True)
    ftable.add_argument("--work-root", required=True)
    ftable.add_argument("--era5", required=True)
    ftable.add_argument("--mapbiomas-dir", required=True)
    ftable.add_argument("--out", required=True)
    ftable.add_argument("--bioma", default="Cerrado")
    ftable.add_argument("--half-m", type=float, default=500.0)
    ftable.set_defaults(func=_cmd_field_table)

    fbase = sub.add_parser("field-baseline", help="RandomForest em sitios de campo")
    fbase.add_argument("--csv", required=True)
    fbase.add_argument("--out-dir", required=True)
    fbase.add_argument("--block-deg", type=float, default=1.0)
    fbase.add_argument("--trees", type=int, default=400)
    fbase.set_defaults(func=_cmd_field_baseline)

    rcv = sub.add_parser("region-cv", help="leave-one-region-out com calibracao local")
    rcv.add_argument("--csv", required=True)
    rcv.add_argument("--out-dir", required=True)
    rcv.add_argument("--calib-frac", type=float, default=0.0)
    rcv.add_argument("--calib-mode", choices=["random", "south", "center"], default="random")
    rcv.add_argument("--cell-px", type=int, default=None)
    rcv.set_defaults(func=_cmd_region_cv)

    rcf = sub.add_parser("region-conformal", help="intervalo conformal por regiao")
    rcf.add_argument("--csv", required=True)
    rcf.add_argument("--out-dir", required=True)
    rcf.add_argument("--calib-frac", type=float, default=0.1)
    rcf.add_argument("--conformal-frac", type=float, default=0.1)
    rcf.add_argument("--cell-px", type=int, default=None)
    rcf.set_defaults(func=_cmd_region_conformal)

    raoa = sub.add_parser("region-aoa", help="Area de Aplicabilidade por regiao")
    raoa.add_argument("--csv", required=True)
    raoa.add_argument("--out-dir", required=True)
    raoa.add_argument("--calib-frac", type=float, default=0.1)
    raoa.add_argument("--cell-px", type=int, default=None)
    raoa.set_defaults(func=_cmd_region_aoa)

    pst = sub.add_parser("polygon-stats", help="estoque e IC por poligono")
    pst.add_argument("--csv", required=True)
    pst.add_argument("--out", default=None)
    pst.add_argument("--filter-col", default=None)
    pst.add_argument("--filter-value", default=None)
    pst.add_argument("--value-col", default="pred")
    pst.add_argument("--class-col", default="mapbiomas_class")
    pst.add_argument("--block-px", type=int, default=5)
    pst.add_argument("--n-boot", type=int, default=400)
    pst.set_defaults(func=_cmd_polygon_stats)

    mrv = sub.add_parser("mrv-check", help="QA/MRV de uma tabela de predicoes")
    mrv.add_argument("--csv", required=True)
    mrv.add_argument("--out", default=None)
    mrv.add_argument("--value-col", default="pred")
    mrv.add_argument("--class-col", default="mapbiomas_class")
    mrv.add_argument("--aoa-col", default="aoa_inside")
    mrv.add_argument("--obs-col", default=None,
                     help="coluna de observado (default: autodetecta observed/agbd)")
    mrv.add_argument("--lo-col", default="lo")
    mrv.add_argument("--hi-col", default="hi")
    mrv.add_argument("--map-raster", default=None,
                     help="opcional: roda QA de raster de mapa (CRS/grade/nodata/bordas)")
    mrv.add_argument("--map-class-raster", default=None,
                     help="opcional: raster de classe para checar alinhamento")
    mrv.add_argument("--domain-classes", default=None,
                     help="override explicito; default = dominio canonico de vegetacao")
    mrv.add_argument("--contract", default=None,
                     help="JSON de contrato; fluxo de produto rejeita dominio ausente")
    mrv.add_argument("--allow-legacy-contract", action="store_true",
                     help="diagnostico: inspeciona contrato legado; resultado nao e produto oficial validado")
    mrv.set_defaults(func=_cmd_mrv_check)

    inv = sub.add_parser("inventory", help="ingere inventario/observacao no esquema canonico")
    inv.add_argument("--source", choices=["plos2018", "ifn", "ornl", "gedi", "ceda"],
                     required=True)
    inv.add_argument("--path", required=True)
    inv.add_argument("--out", required=True)
    inv.add_argument("--usage", default="validation",
                     choices=["training", "calibration", "validation", "benchmark", "excluded"])
    inv.add_argument("--equation", default="AGB_Chave")
    inv.add_argument("--coords", default=None, help="CSV de coordenadas por sitio (ORNL)")
    inv.add_argument("--limit", type=int, default=None)
    inv.add_argument("--max-rows", type=int, default=None)
    inv.set_defaults(func=_cmd_inventory)

    invs = sub.add_parser("inventory-store", help="ingere no store canonico idempotente")
    invs.add_argument("--source", choices=["plos2018", "ifn", "ornl", "gedi", "ceda"],
                      required=True)
    invs.add_argument("--path", required=True)
    invs.add_argument("--store", required=True)
    invs.add_argument("--usage", default="validation",
                      choices=["training", "calibration", "validation", "benchmark", "excluded"])
    invs.add_argument("--equation", default="AGB_Chave")
    invs.add_argument("--coords", default=None)
    invs.add_argument("--limit", type=int, default=None)
    invs.add_argument("--max-rows", type=int, default=None)
    invs.add_argument("--notes", default="")
    invs.add_argument("--force", action="store_true")
    invs.set_defaults(func=_cmd_inventory_store)

    fprep = sub.add_parser("features-prepare", help="prepara features estaticas em lote no store")
    fprep.add_argument("--area", required=True)
    fprep.add_argument("--root", default="data/processed/feature_store")
    fprep.add_argument("--mapbiomas-dir", required=True)
    fprep.add_argument("--biome", default=None)
    fprep.add_argument("--limit", type=int, default=None)
    fprep.add_argument("--size", type=int, default=64)
    fprep.add_argument("--half-m", type=float, default=15.0)
    fprep.add_argument("--history-start", type=int, default=2007)
    fprep.add_argument("--work-dir", default="data/processed/batch_features")
    fprep.add_argument("--default-year", type=int, default=None,
                       help="ano de referencia quando a observacao nao tem reference_date")
    fprep.add_argument("--force", action="store_true",
                       help="reprocessa mesmo as observacoes ja presentes no store")
    fprep.add_argument("--max-cloud", type=int, default=40)
    fprep.add_argument("--jobs", type=int, default=1,
                       help="processos paralelos por observacao (1 = sequencial)")
    fprep.add_argument("--ids", default=None,
                       help="lista de observation_id (virgula) para reprocessar")
    fprep.add_argument("--dry-run", action="store_true")
    fprep.set_defaults(func=_cmd_features_prepare)

    fera = sub.add_parser(
        "features-era5", help="constroi o layer era5 (clima mensal + climatologia causal)")
    fera.add_argument("--area", required=True)
    fera.add_argument("--root", default="data/processed/feature_store")
    fera.add_argument("--era5", required=True, help="NetCDF mensal ERA5-Land")
    fera.add_argument("--biome", default=None)
    fera.add_argument("--limit", type=int, default=None)
    fera.add_argument("--climatology", choices=["causal", "fixed"], default="causal",
                      help="causal = N anos anteriores; fixed = janela 2019-2024")
    fera.add_argument("--clim-years", type=int, default=10)
    fera.add_argument("--reference-month", type=int, default=7)
    fera.add_argument("--include-precip", action="store_true",
                      help="inclui chuva do ERA5 (nao recomendado: use MERGE/CPTEC)")
    fera.add_argument("--force", action="store_true")
    fera.set_defaults(func=_cmd_features_era5)

    fcli = sub.add_parser(
        "features-climate", help="constroi o layer climate (chuva MERGE/CPTEC)")
    fcli.add_argument("--area", required=True)
    fcli.add_argument("--root", default="data/processed/feature_store")
    fcli.add_argument("--nc", required=True, help="NetCDF diario MERGE/CPTEC")
    fcli.add_argument("--cache", required=True, help="CSV de cache por observacao/ano")
    fcli.add_argument("--biome", default=None)
    fcli.add_argument("--limit", type=int, default=None)
    fcli.add_argument("--start-year", type=int, default=2000)
    fcli.add_argument("--end-year", type=int, default=2025)
    fcli.add_argument("--causal-years", type=int, default=10,
                      help="baseline de anomalia: N anos anteriores (0 = janela fixa)")
    fcli.add_argument("--force", action="store_true")
    fcli.set_defaults(func=_cmd_features_climate)

    fmt = sub.add_parser(
        "features-mbtraj",
        help="constroi o layer mb_traj (trajetoria causal de classes MapBiomas)")
    fmt.add_argument("--area", required=True)
    fmt.add_argument("--root", default="data/processed/feature_store")
    fmt.add_argument("--mapbiomas-dir", required=True)
    fmt.add_argument("--start-year", type=int, default=2007)
    fmt.add_argument("--biome", default=None)
    fmt.add_argument("--limit", type=int, default=None)
    fmt.add_argument("--force", action="store_true")
    fmt.set_defaults(func=_cmd_features_mbtraj)

    fqc = sub.add_parser(
        "features-classqc",
        help="constroi o layer class_qc (classe no ponto x buffer MapBiomas)")
    fqc.add_argument("--area", required=True)
    fqc.add_argument("--root", default="data/processed/feature_store")
    fqc.add_argument("--mapbiomas-dir", required=True)
    fqc.add_argument("--half-m", type=float, default=500.0)
    fqc.add_argument("--biome", default=None)
    fqc.add_argument("--limit", type=int, default=None)
    fqc.add_argument("--only-with-layer", default=None,
                     help="restringe a observacoes presentes em outra camada (ex.: static)")
    fqc.add_argument("--force", action="store_true")
    fqc.set_defaults(func=_cmd_features_classqc)

    ien = sub.add_parser(
        "ifn-enrich",
        help="enriquece o painel IFN com correspondencia IBGE e territorio")
    ien.add_argument("--panel", required=True,
                     help="CSV/GPKG do Painel de Biomassa e Carbono")
    ien.add_argument("--uf-dir", required=True,
                     help="diretorio com os ua_<UF>.csv oficiais")
    ien.add_argument("--correspondence", required=True,
                     help="data/reference/ifn_correspondencia_ibge.csv")
    ien.add_argument("--out-dir", required=True)
    ien.add_argument("--equation", default="AGB_Chave")
    ien.add_argument("--usage", default="validation",
                     choices=["training", "calibration", "validation",
                              "benchmark", "excluded"])
    ien.add_argument("--spatial-support", default="footprint",
                     choices=["footprint", "municipio"],
                     help="pegada documentada do conglomerado (padrao) ou municipio")
    ien.add_argument("--municipalities", default=None,
                     help="malha municipal IBGE (shp/gpkg)")
    ien.add_argument("--ibge-vegetation", default=None,
                     help="vege_area.shp do IBGE 1:250.000")
    ien.add_argument("--mapbiomas-pattern", default=None,
                     help="padrao com {year}, ex.: .../mapbiomas_col11_{year}.tif")
    ien.add_argument("--mapbiomas-correspondence", default=None,
                     help="data/reference/ibge_legenda1_para_mapbiomas.csv")
    ien.add_argument("--ibge-version", default="2025-01-01")
    ien.add_argument("--max-units", type=int, default=None)
    ien.set_defaults(func=_cmd_ifn_enrich)

    iva = sub.add_parser(
        "ifn-validate",
        help="valida a correspondencia tematica contra o IBGE no ponto")
    iva.add_argument("--points", required=True)
    iva.add_argument("--ibge-vegetation", required=True)
    iva.add_argument("--correspondence", required=True)
    iva.add_argument("--out-dir", required=True)
    iva.add_argument("--tipologia-col", default="tipologia")
    iva.add_argument("--source-col", default="fonte")
    iva.set_defaults(func=_cmd_ifn_validate)

    iex = sub.add_parser(
        "ifn-export",
        help="exporta pontos e pegadas do IFN enriquecido em GeoPackage")
    iex.add_argument("--enriched", required=True,
                     help="ifn_enriquecido.csv (com lon/lat)")
    iex.add_argument("--out", required=True, help="arquivo .gpkg")
    iex.add_argument("--crs", default="EPSG:4326")
    iex.set_defaults(func=_cmd_ifn_export)

    tgt = sub.add_parser(
        "target-consolidate",
        help="consolida 1 target por UA (Tier A pixel + Tier B celula)")
    tgt.add_argument("--gpkg", required=True,
                     help="ifn_candidatos_espaciais.gpkg")
    tgt.add_argument("--out-csv", required=True, help="tabela de target (.csv)")
    tgt.add_argument("--out-gpkg", default=None,
                     help="opcional: pontos do target (.gpkg)")
    tgt.add_argument("--manifest", default=None,
                     help="opcional: manifesto JSON com hashes e contagens")
    tgt.add_argument("--source", default="IFN/SFB")
    tgt.add_argument("--source-version", default="painel_biomassa_carbono_2025")
    tgt.add_argument("--max-plausible", type=float, default=500.0,
                     help="limite de plausibilidade da mediana (Mg/ha)")
    tgt.add_argument("--biomes", default=None,
                     help="filtro opcional, ex.: 'Amazonia,Cerrado'")
    tgt.set_defaults(func=_cmd_target_consolidate)

    fcat = sub.add_parser(
        "features-catalog",
        help="valida o catalogo de features e calcula o feature_set_hash")
    fcat.add_argument("--catalog", default="data/reference/features_biomassa.csv")
    fcat.add_argument("--groups", default=None,
                      help="grupos separados por virgula, ex.: 'Optico S2,SAR S1'")
    fcat.add_argument("--max-priority", type=int, default=None)
    fcat.add_argument("--include-experimental", action="store_true",
                      help="inclui permitida_experimental (SOC); exige ablacao")
    fcat.add_argument("--out", default=None,
                      help="opcional: CSV do conjunto selecionado")
    fcat.set_defaults(func=_cmd_features_catalog)

    tobs = sub.add_parser(
        "target-observations",
        help="converte o target por UA em observacoes canonicas (e amostra)")
    tobs.add_argument("--target-csv", required=True)
    tobs.add_argument("--out", required=True)
    tobs.add_argument("--manifest", default=None)
    tobs.add_argument("--tier", default=None,
                      help="filtro de tier, ex.: B (Tier B = ~1,1 km)")
    tobs.add_argument("--sample", type=int, default=None,
                      help="tamanho da amostra estratificada")
    tobs.add_argument("--seed", type=int, default=42)
    tobs.add_argument("--min-per-stratum", type=int, default=1)
    tobs.add_argument("--by", default="bioma,fitofisionomia_group",
                      help="colunas de estrato para a amostra")
    tobs.set_defaults(func=_cmd_target_observations)

    fval = sub.add_parser(
        "field-validation",
        help="executa equacao alometrica em arvores e valida o suporte nativo")
    fval.add_argument("--trees", required=True)
    fval.add_argument("--out", required=True,
                      help="prefixo de saida (_trees.csv, _plots.csv, _report.json)")
    fval.add_argument("--equation", default="AGB_Chave_2005_moist",
                      choices=["AGB_Chave_2014", "AGB_Chave_2005_moist",
                               "AGB_Chave_2005_3var", "AGB_palmeira_ORNL",
                               "AGB_liana_ORNL"])
    fval.add_argument("--plot-col", default="plot_id")
    fval.add_argument("--dap-col", default="dap_cm")
    fval.add_argument("--dap-unit", default="cm", choices=["cm", "mm"])
    fval.add_argument("--height-col", default=None)
    fval.add_argument("--wd-col", default=None)
    fval.add_argument("--area-col", default=None)
    fval.add_argument("--date-col", default=None)
    fval.add_argument("--lon-col", default=None)
    fval.add_argument("--lat-col", default=None)
    fval.add_argument("--coord-decimals", type=int, default=None)
    fval.add_argument("--min-dap-cm", type=float, default=5.0)
    fval.add_argument("--predictions", default=None)
    fval.add_argument("--pred-id-col", default=None)
    fval.add_argument("--pred-col", default="pred")
    fval.set_defaults(func=_cmd_field_validation)

    haud = sub.add_parser(
        "harmonization-audit",
        help="audita os cartoes de fonte e o que falta para cada uso")
    haud.add_argument("--schema",
                      default="data/reference/inventarios_esquema.csv")
    haud.add_argument("--out", default=None)
    haud.set_defaults(func=_cmd_harmonization_audit)

    cchk = sub.add_parser(
        "ceos-check",
        help="triagem de parcelas e metricas no protocolo CEOS de AGB")
    cchk.add_argument("--reference", required=True,
                      help="CSV de parcelas de referencia")
    cchk.add_argument("--plot-col", default="plot_id")
    cchk.add_argument("--map-year", type=int, default=None)
    cchk.add_argument("--predictions", default=None,
                      help="CSV com plot_id e pred (opcional)")
    cchk.add_argument("--pred-col", default="pred")
    cchk.add_argument("--lo-col", default="lo")
    cchk.add_argument("--hi-col", default="hi")
    cchk.add_argument("--min-area", type=float, default=0.25)
    cchk.add_argument("--max-lag", type=float, default=2.0)
    cchk.add_argument("--max-accuracy", type=float, default=30.0)
    cchk.add_argument("--min-decimals", type=int, default=4)
    cchk.add_argument("--allow-dependent", action="store_true",
                      help="nao exigir coluna independent=True (criterio do projeto)")
    cchk.add_argument("--min-distance-km", type=float, default=25.0,
                      help="buffer minimo do treino (criterio do projeto; usado se distance_to_training_km existir)")
    cchk.add_argument("--out", default=None)
    cchk.set_defaults(func=_cmd_ceos_check)

    vbase = sub.add_parser(
        "validation-base",
        help="monta a base independente e aplica a triagem CEOS")
    vbase.add_argument("--plos", default=None,
                       help="xlsx S3 do PLOS 2018")
    vbase.add_argument("--ceda", default=None,
                       help="shapefile CEDA Manaus 2014")
    vbase.add_argument("--ornl-agb", default=None,
                       help="CSV ornl_agb_sites.csv")
    vbase.add_argument("--ornl-coords", default=None,
                       help="CSV ornl_sites_coords.csv")
    vbase.add_argument("--maraca-location", default=None,
                       help="location_plot.xlsx do Maraca")
    vbase.add_argument("--maraca-biomass", default=None,
                       help="biomass_carbon.xlsx do Maraca")
    vbase.add_argument("--maraca-min-plots", type=int, default=5,
                       help="minimo de parcelas por celula de 1 km (0,25 ha)")
    vbase.add_argument("--map-year", type=int, default=None)
    vbase.add_argument("--out-dir", default="data/processed/validation_base")
    vbase.set_defaults(func=_cmd_validation_base)

    pfield = sub.add_parser("predict-field", help="prediz AGB com modelo campo-first")
    pfield.add_argument("--model", required=True)
    pfield.add_argument("--csv", required=True)
    pfield.add_argument("--out", default=None)
    pfield.add_argument("--target", default="agb_mg_ha")
    pfield.add_argument("--allow-legacy-contract", action="store_true",
                        help="diagnostico: inspeciona contrato legado; resultado nao e produto oficial validado")
    pfield.add_argument("--contract", default=None,
                        help="JSON de contrato sidecar; deve ser identico ao contrato embutido no bundle")
    pfield.set_defaults(func=_cmd_predict_field)

    mreg = sub.add_parser("model-register", help="registra um modelo no champion/challenger")
    mreg.add_argument("--metrics", required=True)
    mreg.add_argument("--registry", required=True)
    mreg.add_argument("--model-id", default=None)
    mreg.add_argument("--family", default="field_first")
    mreg.add_argument("--status", choices=["challenger", "retired"],
                      default="challenger")
    mreg.add_argument("--notes", default="")
    mreg.set_defaults(func=_cmd_model_register)

    mlist = sub.add_parser("model-list", help="lista modelos registrados")
    mlist.add_argument("--registry", required=True)
    mlist.add_argument("--family", default=None)
    mlist.set_defaults(func=_cmd_model_list)

    mcomp = sub.add_parser("model-compare", help="compara modelos por metrica")
    mcomp.add_argument("--registry", required=True)
    mcomp.add_argument("--metric", default="rmse")
    mcomp.add_argument("--family", default=None)
    mcomp.set_defaults(func=_cmd_model_compare)

    mprom = sub.add_parser("model-promote", help="promove um challenger a champion")
    mprom.add_argument("--registry", required=True)
    mprom.add_argument("--model-id", required=True)
    mprom.add_argument("--reason", required=True)
    mprom.add_argument("--evidence", required=True,
                       help="JSON de evidencia versionada (schema promotion_evidence_v1)")
    mprom.add_argument("--approved-by", required=True,
                       help="responsavel pela aprovacao (registrado no historico)")
    mprom.set_defaults(func=_cmd_model_promote)

    fit = sub.add_parser("fitofisionomia", help="rasteriza fitofisionomia na grade de um raster")
    fit.add_argument("--vector", required=True)
    fit.add_argument("--template", required=True)
    fit.add_argument("--out", required=True)
    fit.add_argument("--attribute", default="legenda_2")
    fit.add_argument("--all-touched", action="store_true")
    fit.set_defaults(func=_cmd_fitofisionomia)

    frec = sub.add_parser("fitofisionomia-reconcile",
                          help="cruza fitofisionomia IBGE com classes MapBiomas")
    frec.add_argument("--fit-raster", required=True)
    frec.add_argument("--mapbiomas-raster", required=True)
    frec.add_argument("--codes", required=True)
    frec.add_argument("--classes", default=None,
                      help="override explicito; default = dominio canonico de vegetacao")
    frec.add_argument("--out", default=None)
    frec.set_defaults(func=_cmd_fitofisionomia_reconcile)

    frecl = sub.add_parser("fitofisionomia-reclassify",
                           help="atualiza grupos do JSON de fitofisionomia")
    frecl.add_argument("--codes", required=True)
    frecl.add_argument("--out", default=None)
    frecl.set_defaults(func=_cmd_fitofisionomia_reclassify)

    fobs = sub.add_parser("features-observations", help="features para observacoes canonicas")
    fobs.add_argument("--observations", required=True)
    fobs.add_argument("--out", required=True)
    fobs.add_argument("--optical-dir", default=None)
    fobs.add_argument("--optical-pattern", default=None)
    fobs.add_argument("--optical-path", default=None)
    fobs.add_argument("--s1-dir", default=None)
    fobs.add_argument("--s1-pattern", default=None)
    fobs.add_argument("--s1-path", default=None)
    fobs.add_argument("--dem-dir", default=None)
    fobs.add_argument("--dem-pattern", default=None)
    fobs.add_argument("--dem-path", default=None)
    fobs.add_argument("--era5", default=None)
    fobs.add_argument("--mapbiomas-dir", default=None)
    fobs.add_argument("--half-m", type=float, default=500.0)
    fobs.add_argument("--texture", action="store_true",
                      help="adiciona GLCM de S2 (NIR) e S1 (VH)")
    fobs.add_argument("--no-history", action="store_true")
    fobs.add_argument("--history-start", type=int, default=2004)
    fobs.add_argument("--history-end", type=int, default=2018)
    fobs.add_argument("--fallback-year", type=int, default=None)
    fobs.add_argument("--max-rows", type=int, default=None)
    fobs.add_argument("--fitofisionomia-vector", default=None)
    fobs.add_argument("--fitofisionomia-attribute", default="legenda_2")
    fobs.set_defaults(func=_cmd_features_observations)

    tfield = sub.add_parser("train-field", help="RandomForest campo-first com bloco+buffer")
    tfield.add_argument("--csv", required=True)
    tfield.add_argument("--out-dir", required=True)
    tfield.add_argument("--target", default="agb_mg_ha")
    tfield.add_argument("--biome", default=None,
                        help="opcional: treina so um bioma, ex.: 'Amazonia' ou 'Cerrado'")
    tfield.add_argument("--block-size-m", type=float, default=100000.0)
    tfield.add_argument("--buffer-m", type=float, default=25000.0)
    tfield.add_argument("--trees", type=int, default=400)
    tfield.add_argument("--min-samples-leaf", type=int, default=3)
    tfield.add_argument("--min-test", type=int, default=3)
    tfield.add_argument("--max-folds", type=int, default=50)
    tfield.add_argument("--conformal-coverage", type=float, default=0.90)
    tfield.add_argument("--algorithm", default="rf",
                        choices=["rf", "extra_trees", "gradient_boosting",
                                 "hist_gradient_boosting", "ridge"])
    tfield.add_argument("--seed", type=int, default=42)
    tfield.add_argument("--no-categoricals", action="store_true")
    tfield.add_argument("--allow-woody-fallback", action="store_true",
                        help="opt-in explicito: mantem linhas woody_fallback no treino (default exclui)")
    tfield.add_argument("--domain-classes", default=None,
                        help="override explicito; default = dominio canonico de vegetacao")
    tfield.set_defaults(func=_cmd_train_field)

    poly = sub.add_parser("polygon", help="estoque e incerteza por poligono (Produto C)")
    poly.add_argument("--input", required=True, help="GeoJSON/GPKG/SHP")
    poly.add_argument("--raster", required=True, help="mapa de AGB em CRS projetado")
    poly.add_argument("--year", type=int, default=None)
    poly.add_argument("--value-band", type=int, default=1)
    poly.add_argument("--class-band", type=int, default=None)
    poly.add_argument("--class-raster", default=None)
    poly.add_argument("--fitofisionomia-band", type=int, default=None)
    poly.add_argument("--fitofisionomia-raster", default=None)
    poly.add_argument("--fitofisionomia-codes", default=None)
    poly.add_argument("--fitofisionomia-groups", default=None,
                      help="grupos elegiveis, ex.: forest,savanna,campestre")
    poly.add_argument("--aoa-raster", default=None)
    poly.add_argument("--aoa-band", type=int, default=None)
    poly.add_argument("--degraded-band", type=int, default=None,
                      help="banda 1=degradado do mapa (ex.: 5 = degraded_mask)")
    poly.add_argument("--uncertainty-band", type=int, default=None,
                      help="banda de incerteza do alvo (Mg/ha) no raster principal")
    poly.add_argument("--uncertainty-raster", default=None,
                      help="raster alinhado de incerteza do alvo (Mg/ha)")
    poly.add_argument("--model-uncertainty-band", type=int, default=None)
    poly.add_argument("--model-uncertainty-raster", default=None)
    poly.add_argument("--sampling-uncertainty", type=float, default=None,
                      help="incerteza de amostragem/desagregacao (Mg/ha)")
    poly.add_argument("--fitofisionomia-substitute", default=None,
                      choices=["mapbiomas_groups_temporary"],
                      help="substituto temporario NOMEADO (nao e fitofisionomia IBGE)")
    poly.add_argument("--domain-classes", default=None,
                      help="override explicito; default = dominio canonico de vegetacao")
    poly.add_argument("--contract", default=None,
                      help="JSON de contrato; fluxo de produto rejeita dominio ausente")
    poly.add_argument("--supported-classes", default=None,
                      help="classes com suporte amostral (separadas por virgula)")
    poly.add_argument("--allow-legacy-contract", action="store_true",
                      help="diagnostico: inspeciona contrato legado; resultado nao e produto oficial validado")
    poly.add_argument("--allow-outside-domain", action="store_true")
    poly.add_argument("--require-aoa", action="store_true")
    poly.add_argument("--block-size-m", type=float, default=5000.0)
    poly.add_argument("--chunk-rows", type=int, default=2048)
    poly.add_argument("--n-boot", type=int, default=400)
    poly.add_argument("--out", default=None)
    poly.set_defaults(func=_cmd_polygon)

    amap = sub.add_parser("annual-map", help="mapa anual de AGB por pixel (prototipo)")
    amap.add_argument("--model", required=True)
    amap.add_argument("--s2", required=True)
    amap.add_argument("--dem", required=True)
    amap.add_argument("--era5", default=None, help="opcional; ignorado se o modelo nao usa")
    amap.add_argument("--era5-climatology", choices=["causal", "fixed"], default="causal",
                      help="janela da climatologia ERA5; use a mesma do treino (causal = "
                           "N anos anteriores)")
    amap.add_argument("--era5-clim-years", type=int, default=10)
    amap.add_argument("--era5-include-precip", action="store_true",
                      help="inclui chuva ERA5 (nao recomendado; use MERGE/CPTEC)")
    amap.add_argument("--merge-nc", default=None,
                      help="NetCDF diario MERGE/CPTEC para features clim_*")
    amap.add_argument("--merge-causal-years", type=int, default=10)
    amap.add_argument("--landsat-tif", default=None,
                      help="raster Landsat C2 L2 alinhado (bandas blue..swir22,nobs); gera ls_* no mapa")
    amap.add_argument("--mapbiomas-dir", required=True)
    amap.add_argument("--year", type=int, required=True)
    amap.add_argument("--out", required=True)
    amap.add_argument("--block", type=int, default=100)
    amap.add_argument("--resolution", type=int, default=30)
    amap.add_argument("--training-csv", default=None)
    amap.add_argument("--residuals", default=None)
    amap.add_argument("--ndfi-threshold", type=float, default=0.55,
                      help="limiar de NDFI para mascarar degradacao em floresta (classe 3); "
                           "0,55 calibrado em FN/PAR (docs/88)")
    amap.add_argument("--no-ndfi-mask", action="store_true",
                      help="desativa a mascara de degradacao por NDFI")
    amap.add_argument("--ndfi-raster", default=None,
                      help="raster NDFI de data unica (ou 6 bandas S2) para a mascara; "
                           "sobrepoe o NDFI do composto anual")
    amap.add_argument("--mask-degraded", action="store_true",
                      help="comportamento antigo: exclui degradacao (NDFI) em vez de estimar")
    amap.add_argument("--retention-r-min", type=float, default=None,
                      help="retencao minima de AGB em degradacao (default 0.10)")
    amap.add_argument("--retention-alpha", type=float, default=None,
                      help="curvatura severidade->retencao (default 1.0)")
    amap.add_argument("--allow-legacy-contract", action="store_true",
                      help="diagnostico: inspeciona contrato legado; resultado nao e produto oficial validado")
    amap.set_defaults(func=_cmd_annual_map)

    mint = sub.add_parser("map-intervals", help="adiciona IC90 a um mapa por pixel")
    mint.add_argument("--map", required=True)
    mint.add_argument("--residuals", required=True)
    mint.add_argument("--out", required=True)
    mint.set_defaults(func=_cmd_map_intervals)

    ls = sub.add_parser("landsat", help="janela Landsat C2 L2 em torno de uma data (MPC)")
    ls.add_argument("--lon", type=float, required=True)
    ls.add_argument("--lat", type=float, required=True)
    ls.add_argument("--date", required=True)
    ls.add_argument("--out", required=True)
    ls.add_argument("--half-m", type=float, default=500.0)
    ls.add_argument("--days", type=int, default=45)
    ls.add_argument("--max-items", type=int, default=6)
    ls.set_defaults(func=_cmd_landsat)

    lss = sub.add_parser("landsat-sites", help="janelas Landsat por sitio de campo")
    lss.add_argument("--sites", required=True)
    lss.add_argument("--out-dir", required=True)
    lss.add_argument("--bioma", default="Cerrado")
    lss.add_argument("--year-start", type=int, default=2004)
    lss.add_argument("--year-end", type=int, default=2014)
    lss.add_argument("--half-m", type=float, default=500.0)
    lss.add_argument("--days", type=int, default=45)
    lss.add_argument("--max-items", type=int, default=6)
    lss.add_argument("--dem-half", type=float, default=0.02)
    lss.set_defaults(func=_cmd_landsat_sites)

    lft = sub.add_parser("landsat-field-table", help="tabela de campo com Landsat na data")
    lft.add_argument("--sites", required=True)
    lft.add_argument("--work-root", required=True)
    lft.add_argument("--era5", required=True)
    lft.add_argument("--mapbiomas-dir", required=True)
    lft.add_argument("--out", required=True)
    lft.add_argument("--bioma", default="Cerrado")
    lft.add_argument("--half-m", type=float, default=500.0)
    lft.set_defaults(func=_cmd_landsat_field_table)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
