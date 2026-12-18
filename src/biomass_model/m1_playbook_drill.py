"""Drill end-to-end do playbook M1 em fixture/temp (D-T70, Passo 50).

Executa o caminho completo em diretorio temporario ``drill_*`` fora de
``data/`` e limpa tudo ao final: preflight de fixture -> intake de fixture ->
ledger v3 de fixture -> LOSO/ceos-check -> runner G2 -> dossie em modo
fixture -> status R-06 de fixture. Nenhum artefato gerado entra em
``data/reference/``; nenhum aceite oficial; ledger real e runner oficial
permanecem byte-identicos. Toda escrita passa por ``assert_drill_target``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .validation.coordinates_preflight import run_preflight
from .validation.r06_intake import run_intake
from .validation.r13_r09_dossier import build_r13_r09_dossier

DRILL_SCHEMA_VERSION = "m1_playbook_drill_v1"
REAL_LEDGER_V2 = "data/reference/validation/r06_block_ledger_v2.json"
REAL_G2 = "data/reference/validation/g2_acceptance_current_v1.json"


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_drill_target(path: str | Path, drill_root: str | Path) -> Path:
    """Recusa qualquer escrita fora do diretorio temp do drill."""
    root = Path(drill_root).resolve()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"escrita fora do drill temp proibida: {candidate}"
        ) from exc
    if not resolved.name.startswith("drill_"):
        raise ValueError(
            f"arquivo do drill deve ter prefixo drill_: {resolved.name}"
        )
    return resolved


def _write_text(path: Path, text: str, drill_root: Path) -> Path:
    target = assert_drill_target(path, drill_root)
    target.write_text(text, encoding="utf-8")
    return target


def _write_json(path: Path, payload: Any, drill_root: Path) -> Path:
    return _write_text(
        path, json.dumps(payload, indent=2, ensure_ascii=False, default=str),
        drill_root,
    )


def _write_csv(path: Path, frame: pd.DataFrame, drill_root: Path) -> Path:
    target = assert_drill_target(path, drill_root)
    frame.to_csv(target, index=False)
    return target


def _observations() -> pd.DataFrame:
    rows = []
    for i in range(60):
        biome = "Amazônia" if i < 30 else "Cerrado"
        rows.append({
            "observation_id": f"drill_obs_{i}",
            "source": "DRILL_S1" if i % 2 == 0 else "DRILL_S2",
            "biome": biome,
            "year": 2019,
            "reference_date": "2019-01-01",
            "lon": -50.0 - 0.01 * i,
            "lat": -15.0 - 0.01 * i,
            "support_area_ha": 0.5,
            "agb_mg_ha": float(100.0 + 0.5 * i),
            "mapbiomas_class": 3,
            "allometric_equation": "Chave2005",
            "biomass_definition": "aboveground woody biomass",
            "independent": True,
            "used_in_fit": False,
            "location_accuracy_m": 10.0,
            "coord_decimals": 6.0,
            "has_height": False,
            "has_wood_density": False,
            "tree_reproducible": False,
            "is_holdout_i08": False,
            "crs": "EPSG:4326",
            "f1": float(1.0 + 0.1 * i),
            "f2": float(np.sin(i / 3.0) + 2.0),
        })
    return pd.DataFrame(rows)


def _checklist() -> pd.DataFrame:
    return pd.DataFrame([{
        "source_id": "DRILL_I22",
        "source": "DRILL_FIXTURE",
        "status": "drill_fixture_only",
        "eligibility": "drill_fixture_only",
        "recommended_role": "drill_fixture_only",
        "blockers": "",
        "parcel_support_ha": "0.5 ha",
        "spatial_accuracy": "10 m",
        "height_available": "sim",
        "wood_density_available": "sim",
        "year_range": "2019",
        "provenance_license": "CC BY 4.0",
    }])


def _tree_metadata(raw_sha: str) -> dict[str, Any]:
    return {
        "tree_file_sha256": raw_sha,
        "equation": {
            "name": "Chave2005", "version": "2005", "executable": True,
            "source": "Chave et al. 2005",
        },
        "wood_density": {"source": "GWDD", "rank": "genus"},
        "height_imputation": {"method": "medicao_direta"},
        "plot_aggregation_rule": "soma_agb_por_parcela/area",
    }


def _fixture_r09() -> dict[str, Any]:
    return {
        "independent_sites": True,
        "holdout_i08_excluded": True,
        "methods": ["cv_plus", "grouped_conformal"],
        "by_stratum": {
            "Amazônia": {"n": 30, "coverage_ic90": 0.90, "width_mean": 120.0,
                         "method": "cv_plus"},
            "Cerrado": {"n": 30, "coverage_ic90": 0.88, "width_mean": 95.0,
                        "method": "grouped_conformal"},
        },
    }


def _fixture_r13() -> dict[str, Any]:
    return {
        "n_independent_plots": 30,
        "independent_sites": True,
        "holdout_i08_excluded": True,
        "stock_sum_check_matches": True,
        "stock_total_mg": 12345.6,
        "ic90_total_mg": [11000.0, 14000.0],
        "components_d_t10": {
            "used": ["model", "spatial_block_bootstrap"],
            "excluded": ["reference_alometry"],
            "declared": True,
        },
    }


def run_m1_playbook_drill(
    root: str | Path = ".", *, workdir: str | Path | None = None,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root).resolve()
    real_ledger = root_p / REAL_LEDGER_V2
    real_g2 = root_p / REAL_G2
    ledger_before = _sha256(real_ledger)
    g2_before = _sha256(real_g2)
    ref_before = sorted(
        p.relative_to(root_p).as_posix()
        for p in (root_p / "data" / "reference").rglob("*")
        if p.is_file()
    ) if (root_p / "data" / "reference").exists() else []
    real_g2_payload = (
        json.loads(real_g2.read_text(encoding="utf-8"))
        if real_g2.exists() else {}
    )
    if bool(real_g2_payload.get("g2_closed")):
        raise ValueError("drill recusa rodar com G2 oficial fechado")

    base = str(Path(workdir).resolve()) if workdir is not None else None
    with tempfile.TemporaryDirectory(prefix="drill_", dir=base) as tmp:
        drill_root = Path(tmp).resolve()
        # 1) preflight de fixture
        raw_pre = _write_text(
            drill_root / "drill_preflight_raw.txt", "fixture raw drill\n",
            drill_root,
        )
        pre_input = _write_json(drill_root / "drill_preflight_input.json", {
            "fixture_mode": True,
            "records": [{
                "record_id": "drill_p1", "lat": -3.4, "lon": -61.4,
                "area_ha": 0.5, "year": 2019, "height_m": 25.0,
                "wd_g_cm3": 0.6,
            }],
            "raw_files": [raw_pre.name],
        }, drill_root)
        preflight = run_preflight(
            pre_input, root=drill_root, date=date,
            real_data_confirmed=True, fixture_mode=False,
        )
        if preflight.get("ready_for_intake") is not True:
            raise ValueError(f"preflight de fixture falhou: {preflight.get('failure_codes')}")

        # 2) intake de fixture + ledger v3 de fixture
        raw = _write_text(drill_root / "drill_raw_trees.csv", "plot,agb\np1,10\n",
                          drill_root)
        checklist = _write_csv(drill_root / "drill_checklist.csv", _checklist(),
                               drill_root)
        obs_path = _write_csv(drill_root / "drill_observations.csv",
                              _observations(), drill_root)
        ledger_v2 = _write_json(drill_root / "drill_ledger_v2.json", {
            "schema_version": "r06_block_ledger_v2",
            "date": date,
            "blocks": [{
                "source_id": "DRILL_I22",
                "owner": "drill_fixture_only",
                "deadline": "sem_prazo_drill_fixture",
                "prefilled_ceos_checklist": {"area_ha": ">=0.25"},
            }],
            "g2_state": {"status": "drill_fixture", "g2_closed": False,
                         "n_eligible": 0},
        }, drill_root)
        ledger_v3 = drill_root / "drill_ledger_v3.json"
        intake_report_path = drill_root / "drill_intake_report.json"
        tree_meta = _tree_metadata(_sha256(raw) or "")
        tree_meta_path = _write_json(drill_root / "drill_tree_metadata.json",
                                     tree_meta, drill_root)
        assert_drill_target(ledger_v3, drill_root)
        assert_drill_target(intake_report_path, drill_root)
        report = run_intake(
            source_id="DRILL_I22", observations_path=obs_path,
            map_year=2019, raw_files=[raw], checklist_csv=checklist,
            tree_metadata=tree_meta_path, feature_cols=("f1", "f2"),
            real_data_confirmed=True, dry_run=False,
            ledger_v2_path=ledger_v2, ledger_v3_path=ledger_v3,
            report_path=intake_report_path, date=date, seed=0,
            n_estimators=5,
        )
        if report.get("status") != "closed" or report.get("g2_closed") is not True:
            raise ValueError(
                f"intake de fixture nao fechou no drill: {report.get('stage_failures')}"
            )
        runner = report["stages"]["g2_acceptance_runner_v1"]["result"]
        loso_summary = report["stages"]["loso_source_eval"]["summary"]

        # 3) dossie em modo fixture + status R-06 de fixture
        dossier = build_r13_r09_dossier(
            g2_runner=runner, r09_metrics=_fixture_r09(),
            r13_product=_fixture_r13(),
            source_hashes={
                "drill_intake_report.json": {
                    "sha256": _sha256(intake_report_path),
                },
                "drill_ledger_v3.json": {"sha256": _sha256(ledger_v3)},
            },
            date=date,
        )
        dossier_fixture = copy.deepcopy(dossier)
        dossier_fixture.update({
            "fixture_only": True,
            "official_acceptance": False,
            "official_artifact_written": False,
            "drill_prefix": "drill_",
            "note": "Dossie gerado em modo fixture no drill M1 (D-T70); nao e "
                    "evidencia oficial, nao e assinado, nao produz aceite.",
        })
        dossier_path = _write_json(drill_root / "drill_dossier_fixture.json",
                                   dossier_fixture, drill_root)
        r06_fixture = {
            "schema_version": "r06_status_v1",
            "date": date,
            "ticket": "D-T70 drill fixture (Passo 50)",
            "fixture_only": True,
            "official": False,
            "status": "fixture_closed_not_official",
            "g2_closed_in_fixture": bool(runner.get("g2_closed")),
            "g2_closed_official": False,
            "dossier_status_in_fixture": dossier.get("status"),
            "dossier_ready_for_signoff_in_fixture": bool(
                dossier.get("ready_for_signoff")
            ),
            "ledger_v3_fixture_sha256": _sha256(ledger_v3),
            "note": "Status R-06 de fixture do drill M1; nao e status oficial "
                    "e e removido com o diretorio drill_.",
        }
        r06_path = _write_json(drill_root / "drill_r06_status.json",
                               r06_fixture, drill_root)
        files_in_drill = sorted((
            {"path": p.name, "bytes": int(p.stat().st_size),
             "sha256": _sha256(p)}
            for p in drill_root.iterdir() if p.is_file()
        ), key=lambda item: item["path"])
        summary = {
            "schema_version": DRILL_SCHEMA_VERSION,
            "date": date,
            "ticket": "D-T70 (Passo 50)",
            "status": "ok_fixture_only",
            "fixture_only": True,
            "official_acceptance": False,
            "drill_prefix": "drill_",
            "preflight": {
                "ready_for_intake": True,
                "no_ledger_written": bool(preflight.get("no_ledger_written")),
                "g2_closed": bool(preflight.get("g2_closed")),
            },
            "intake": {
                "status": report.get("status"),
                "g2_closed_in_fixture": bool(report.get("g2_closed")),
                "n_eligible": int(runner.get("n_eligible") or 0),
                "loso_oof_coverage": loso_summary.get("oof_coverage")
                if isinstance(loso_summary, dict) else None,
                "loso_n_folds": loso_summary.get("n_folds")
                if isinstance(loso_summary, dict) else None,
            },
            "dossier": {
                "fixture_only": True,
                "status": dossier_fixture.get("status"),
                "ready_for_signoff": bool(dossier_fixture.get("ready_for_signoff")),
                "signed": bool(dossier_fixture.get("signed")),
                "acceptance_decision_taken": bool(
                    dossier_fixture.get("acceptance_decision_taken")
                ),
                "no_acceptance_number_produced": bool(
                    dossier_fixture.get("no_acceptance_number_produced")
                ),
            },
            "r06_fixture_status": r06_fixture["status"],
            "drill_files": files_in_drill,
            "real_ledger_v2": {
                "path": REAL_LEDGER_V2,
                "before_sha256": ledger_before,
                "after_sha256": _sha256(real_ledger),
                "unchanged": ledger_before == _sha256(real_ledger),
            },
            "real_g2_current": {
                "path": REAL_G2,
                "before_sha256": g2_before,
                "after_sha256": _sha256(real_g2),
                "unchanged": g2_before == _sha256(real_g2),
                "g2_closed": bool(real_g2_payload.get("g2_closed")),
            },
            "wrote_data_reference": False,
            "persisted_outside_fixture": False,
            "g2_closed_persisted_outside_fixture": False,
            "note": "Drill M1 em fixture/temp (D-T70): todos os artefatos "
                    "drill_* sao removidos; nenhum artefato em data/reference; "
                    "M1 real continua bloqueado; nenhum aceite oficial.",
        }
    ref_after = sorted(
        p.relative_to(root_p).as_posix()
        for p in (root_p / "data" / "reference").rglob("*")
        if p.is_file()
    ) if (root_p / "data" / "reference").exists() else []
    summary["real_ledger_v2"]["after_sha256"] = _sha256(real_ledger)
    summary["real_ledger_v2"]["unchanged"] = ledger_before == _sha256(real_ledger)
    summary["real_g2_current"]["after_sha256"] = _sha256(real_g2)
    summary["real_g2_current"]["unchanged"] = g2_before == _sha256(real_g2)
    summary["reference_files_unchanged"] = ref_before == ref_after
    summary["cleanup_done"] = not drill_root.exists() if "drill_root" in locals() else True
    if ledger_before != _sha256(real_ledger) or g2_before != _sha256(real_g2):
        raise ValueError("drill alterou artefato real; abortar")
    if ref_before != ref_after:
        raise ValueError("drill escreveu em data/reference; abortar")
    return summary


__all__ = [
    "DRILL_SCHEMA_VERSION",
    "REAL_G2",
    "REAL_LEDGER_V2",
    "assert_drill_target",
    "run_m1_playbook_drill",
]
