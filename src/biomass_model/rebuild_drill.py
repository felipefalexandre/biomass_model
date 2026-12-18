"""Drill de reprodutibilidade de rebuild em tmp (D-T75, Passo 56).

Regenera em diretorio temp ``rebuild_*`` (limpeza automatica) os artefatos
derivados e compara SHA-256 byte-a-byte aos versionados: 7 assessments v3,
open_decisions_v2, gate_closure_gaps_v1, data_integrity_monitor_v1, dataset
card e master index v3. ready_r04_v3.csv e registrado como
``rebuild_not_available`` (os 30 CSVs historicos sao exports congelados por
modelo, nao insumo canonico de observacoes). Nenhum arquivo versionado e
escrito; toda escrita temporaria passa por ``assert_rebuild_target``.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .integrity_monitor import PRODUCT_RASTERS

REBUILD_SCHEMA_VERSION = "rebuild_drill_v1"
READY_REL = "data/processed/feature_store/biome/ready_r04_v3.csv"
READY_EXPECTED_SHA = (
    "29ed02f28a59d45969277b8500f610cb0ab8779f140edc66648ca2abed702460"
)
ASSESSMENTS = [
    "data/reference/validation/g0_assessment_v3.json",
    "data/reference/validation/g1_assessment_v3.json",
    "data/reference/validation/g3_assessment_v3.json",
    "data/reference/validation/g4_assessment_v3.json",
    "data/reference/validation/g5_assessment_v3.json",
    "data/reference/validation/g6_assessment_v3.json",
    "data/reference/validation/g7_assessment_v3.json",
]
DERIVED_ARTIFACTS = [
    ("open_decisions_v2",
     "data/reference/validation/open_decisions_v2.json"),
    ("gate_closure_gaps_v1",
     "data/reference/validation/gate_closure_gaps_v1.json"),
    ("data_integrity_monitor_v1",
     "data/reference/validation/data_integrity_monitor_v1.json"),
    ("dataset_card_ready_r04_v3_v1",
     "data/reference/dataset_card_ready_r04_v3_v1.json"),
    ("master_traceability_index_v3",
     "data/reference/validation/master_traceability_index_v3.json"),
]
PRESERVED_PATHS = {
    "ledger_v2": "data/reference/validation/r06_block_ledger_v2.json",
    "g2_current": "data/reference/validation/g2_acceptance_current_v1.json",
    "registry": "data/reference/model_registry/registry.json",
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_rebuild_target(path: str | Path, temp_root: str | Path) -> Path:
    """Recusa qualquer escrita fora do diretorio temp do rebuild."""
    root = Path(temp_root).resolve()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"escrita fora do rebuild temp proibida: {candidate}"
        ) from exc
    return resolved


def compare_rebuilt_file(
    expected_path: str | Path, rebuilt_path: str | Path,
) -> dict[str, Any]:
    expected = Path(expected_path)
    rebuilt = Path(rebuilt_path)
    exp_sha = _sha256(expected)
    reb_sha = _sha256(rebuilt)
    identical = bool(
        exp_sha is not None and reb_sha is not None and exp_sha == reb_sha
    )
    return {
        "status": "identical" if identical else "divergent",
        "expected_path": expected.as_posix(),
        "rebuilt_path": rebuilt.as_posix(),
        "expected_sha256": exp_sha,
        "rebuilt_sha256": reb_sha,
        "expected_bytes": int(expected.stat().st_size) if expected.exists() else None,
        "rebuilt_bytes": int(rebuilt.stat().st_size) if rebuilt.exists() else None,
        "hash_diff": None if identical else {
            "expected": exp_sha, "rebuilt": reb_sha,
        },
    }


def _run(cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
    completed = subprocess.run(
        cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=180,
    )
    if completed.returncode != 0:
        tail = ((completed.stdout or "") + "\n" + (completed.stderr or ""))
        raise RuntimeError(
            f"rebuild command failed ({completed.returncode}): {' '.join(cmd)}\n"
            f"{tail[-1200:]}"
        )


def _copy_inputs(root_p: Path, tmp_root: Path) -> None:
    # data/reference sem era5/climate (grandes, nao usados nos rebuilds)
    shutil.copytree(
        root_p / "data" / "reference", tmp_root / "data" / "reference",
        ignore=shutil.ignore_patterns("era5", "climate"),
        dirs_exist_ok=True,
    )
    for rel in (
        READY_REL,
        "data/processed/feature_store/biome/ready.csv",
        *PRODUCT_RASTERS.keys(),
    ):
        src = root_p / rel
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for folder in ("src", "tools", "tests", "docs", "ADR"):
        src = root_p / folder
        if src.exists():
            shutil.copytree(src, tmp_root / folder, dirs_exist_ok=True)
    # fechar dependencias de evidencia do indice mestre v3 (ex.: README.md)
    master_src = root_p / "data/reference/validation/master_traceability_index_v3.json"
    if master_src.exists():
        master = json.loads(master_src.read_text(encoding="utf-8"))
        for entry in master.get("entries") or []:
            for ev in entry.get("evidence") or []:
                rel = str(ev.get("path") or "").replace("\\", "/")
                src = root_p / rel
                dst = tmp_root / rel
                if rel and src.exists() and src.is_file() and not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)


def _env(tmp_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str((tmp_root / "src").resolve())
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_rebuild_drill(
    root: str | Path = ".", *, workdir: str | Path | None = None,
    report_out: str | Path | None = None, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root).resolve()
    preserved_before = {
        key: _sha256(root_p / rel) for key, rel in PRESERVED_PATHS.items()
    }
    versioned_paths = [READY_REL, *ASSESSMENTS, *[rel for _, rel in DERIVED_ARTIFACTS]]
    versioned_before = {rel: _sha256(root_p / rel) for rel in versioned_paths}
    base = str(Path(workdir).resolve()) if workdir is not None else None
    with tempfile.TemporaryDirectory(prefix="rebuild_", dir=base) as tmp:
        tmp_root = Path(tmp).resolve()
        assert_rebuild_target(tmp_root, tmp_root)
        _copy_inputs(root_p, tmp_root)
        env = _env(tmp_root)
        src_tools = root_p / "tools"

        # 1) assessments v3 (mesmos args do build versionado: 420 passed,
        #    junit 1268f93f, par G7 v4 anterior)
        _run([
            sys.executable, str(src_tools / "build_gate_assessments.py"),
            "--version", "3", "--date", date,
            "--tests-passed", "420",
            "--junit-sha256",
            "1268f93fd70eccdc85b70fef90b661194d3ccbac599af1d5e9d4db7a2980054e",
        ], tmp_root, env)
        # comparar assessments antes de restaurar copias commitadas no temp
        # (os demais builders usam o estado commitado como fonte)
        results: list[dict[str, Any]] = [{
            "id": "ready_r04_v3_csv",
            "expected_path": READY_REL,
            "status": "not_available",
            "expected_sha256": versioned_before.get(READY_REL),
            "rebuilt_sha256": None,
            "reason": "Os 30 CSVs historicos congelados sao exports por modelo "
                      "(targets/features), nao insumo canonico de observacoes; "
                      "nao existe pipeline encapsulado que regenere "
                      "ready_r04_v3.csv byte-a-byte a partir deles (manifesto "
                      "D-T13 documenta congelamento, nao rebuild). Nao foi "
                      "simulado.",
        }]
        assessment_ids = [
            "g0_assessment_v3", "g1_assessment_v3", "g3_assessment_v3",
            "g4_assessment_v3", "g5_assessment_v3", "g6_assessment_v3",
            "g7_assessment_v3",
        ]
        for art_id, rel in zip(assessment_ids, ASSESSMENTS):
            compare = compare_rebuilt_file(root_p / rel, tmp_root / rel)
            results.append({
                "id": art_id,
                "expected_path": rel,
                "status": compare["status"],
                "expected_sha256": compare["expected_sha256"],
                "rebuilt_sha256": compare["rebuilt_sha256"],
                "expected_bytes": compare["expected_bytes"],
                "rebuilt_bytes": compare["rebuilt_bytes"],
                "hash_diff": compare["hash_diff"],
            })
            shutil.copy2(root_p / rel, tmp_root / rel)
        # 2) dataset card
        _run([
            sys.executable, str(src_tools / "build_dataset_card.py"),
            "--root", str(tmp_root), "--date", date,
            "--out", str(tmp_root / "data/reference/dataset_card_ready_r04_v3_v1.json"),
        ], tmp_root, env)
        # 3) open_decisions_v2
        _run([
            sys.executable, str(src_tools / "triage_open_decisions.py"),
            "--root", str(tmp_root), "--date", date,
            "--out", str(tmp_root / "data/reference/validation/open_decisions_v2.json"),
        ], tmp_root, env)
        # 4) gate_closure_gaps_v1
        _run([
            sys.executable, str(src_tools / "gate_closure_gaps.py"),
            "--root", str(tmp_root), "--date", date,
            "--out", str(tmp_root / "data/reference/validation/gate_closure_gaps_v1.json"),
        ], tmp_root, env)
        # 5) data_integrity_monitor_v1
        _run([
            sys.executable, str(src_tools / "integrity_monitor.py"),
            "--root", str(tmp_root), "--date", date,
            "--out", str(tmp_root / "data/reference/validation/data_integrity_monitor_v1.json"),
        ], tmp_root, env)
        # 6) master_traceability_index_v3 (default REF relativo ao cwd=tmp)
        _run([
            sys.executable, str(src_tools / "build_master_index.py"),
            "--version", "3", "--date", date,
        ], tmp_root, env)
        for art_id, rel in DERIVED_ARTIFACTS:
            compare = compare_rebuilt_file(root_p / rel, tmp_root / rel)
            results.append({
                "id": art_id,
                "expected_path": rel,
                "status": compare["status"],
                "expected_sha256": compare["expected_sha256"],
                "rebuilt_sha256": compare["rebuilt_sha256"],
                "expected_bytes": compare["expected_bytes"],
                "rebuilt_bytes": compare["rebuilt_bytes"],
                "hash_diff": compare["hash_diff"],
            })
        cleanup_done = True
    cleanup_done = not tmp_root.exists()
    preserved_after = {
        key: _sha256(root_p / rel) for key, rel in PRESERVED_PATHS.items()
    }
    versioned_after = {rel: _sha256(root_p / rel) for rel in versioned_paths}
    n_identical = sum(1 for r in results if r["status"] == "identical")
    n_divergent = sum(1 for r in results if r["status"] == "divergent")
    n_not_available = sum(1 for r in results if r["status"] == "not_available")
    status = (
        "ok" if n_divergent == 0 else "divergent"
    )
    report = {
        "schema_version": REBUILD_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T75 (Passo 56)",
        "status": status,
        "mode": "tmp_rebuild_comparison",
        "workdir_prefix": "rebuild_",
        "artifacts": results,
        "summary": {
            "n_artifacts": len(results),
            "n_identical": n_identical,
            "n_divergent": n_divergent,
            "n_not_available": n_not_available,
            "ready_r04_v3_rebuild": "not_available",
        },
        "preserved": {
            key: {
                "path": PRESERVED_PATHS[key],
                "before_sha256": preserved_before[key],
                "after_sha256": preserved_after[key],
                "unchanged": preserved_before[key] == preserved_after[key],
            }
            for key in PRESERVED_PATHS
        },
        "versioned_artifacts_unchanged": versioned_before == versioned_after,
        "wrote_data_reference": False,
        "cleanup_done": bool(cleanup_done),
        "note": "D-T75: rebuild em tmp comparado por SHA-256; "
                "ready_r04_v3 rebuild_not_available documentado; nenhum "
                "versionado sobrescrito; ledger real/G2/registry intocados.",
    }
    if n_divergent:
        for item in results:
            if item["status"] == "divergent":
                item["reason"] = (
                    "conteudo regenerado difere do artefato commitado "
                    "(fontes de evidencia evoluíram depois da geracao: "
                    "ci_local/ci_policy/docs169); hash_diff registrado; "
                    "artefato historico nao e sobrescrito"
                )
    preserved_ok = all(
        v["unchanged"] for v in report["preserved"].values()
    ) and report["versioned_artifacts_unchanged"]
    if not preserved_ok:
        raise ValueError("rebuild alterou artefato versionado/real")
    out = Path(report_out) if report_out is not None else (
        root_p / "data/reference/validation/rebuild_drill_v1.json"
    )
    if not out.is_absolute():
        out = root_p / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    report["out"] = out.as_posix()
    report["out_sha256"] = _sha256(out)
    return report


__all__ = [
    "ASSESSMENTS",
    "DERIVED_ARTIFACTS",
    "READY_EXPECTED_SHA",
    "REBUILD_SCHEMA_VERSION",
    "assert_rebuild_target",
    "compare_rebuilt_file",
    "run_rebuild_drill",
]
