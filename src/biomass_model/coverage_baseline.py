"""Baseline de cobertura e guarda de nao-regressao (D-T76, Passo 57).

Mede cobertura offline com coverage.py se instalado; caso ausente, usa
fallback declarado honestamente: contagem de modulos/linhas e funcoes de
teste por arquivo, sem fingir cobertura de linha. Guarda: queda > 0 p.p.
em modulo critico (coverage.py) ou queda nas contagens fallback dos alvos
criticos falha o teste; sem meta absoluta.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

COVERAGE_BASELINE_SCHEMA_VERSION = "coverage_baseline_v1"
COVERAGE_PATH = "data/reference/validation/coverage_baseline_v1.json"
CRITICAL_TARGETS: dict[str, dict[str, Any]] = {
    "validation": {
        "path": "src/biomass_model/validation", "kind": "directory",
        "keywords": ["biomass_model.validation", "validation."],
    },
    "ci_policy": {
        "path": "src/biomass_model/ci_policy.py", "kind": "file",
        "keywords": ["ci_policy"],
    },
    "process_guards": {
        "path": "src/biomass_model/process_guards.py", "kind": "file",
        "keywords": ["process_guards"],
    },
    "master_index": {
        "path": "src/biomass_model/master_index.py", "kind": "file",
        "keywords": ["master_index"],
    },
    "audit_g7": {
        "path": "src/biomass_model/audit_g7.py", "kind": "file",
        "keywords": ["audit_g7"],
    },
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _code_lines(path: Path) -> int:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return 0
    return sum(
        1 for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    )


def _discover_tests(root: Path) -> list[dict[str, Any]]:
    out = []
    tests_dir = root / "tests"
    if not tests_dir.exists():
        return out
    for path in sorted(tests_dir.glob("test_*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        except SyntaxError:
            continue
        n_tests = sum(
            1 for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
        out.append({
            "path": path.relative_to(root).as_posix(),
            "n_tests": int(n_tests),
            "bytes": int(path.stat().st_size),
            "text": path.read_text(encoding="utf-8-sig"),
        })
    return out


def _fallback_for_target(
    root: Path, spec: dict[str, Any], tests: list[dict[str, Any]],
) -> dict[str, Any]:
    target = root / spec["path"]
    if spec["kind"] == "directory":
        files = sorted(target.glob("*.py")) if target.exists() else []
    else:
        files = [target] if target.exists() else []
    keywords = list(spec["keywords"])
    referenced_files = 0
    referenced_tests = 0
    for test in tests:
        if any(k in test["text"] for k in keywords):
            referenced_files += 1
            referenced_tests += int(test["n_tests"])
    return {
        "n_modules": len(files),
        "n_code_lines": sum(_code_lines(p) for p in files),
        "n_test_files_referencing": referenced_files,
        "n_tests_referencing": referenced_tests,
        "files": [
            {"path": p.relative_to(root).as_posix(), "code_lines": _code_lines(p)}
            for p in files
        ][:200],
    }


def _measure_with_coverage(root: Path) -> dict[str, Any] | None:
    """Tenta coverage.py local/offline; retorna None se indisponivel/falhar."""
    if importlib.util.find_spec("coverage") is None:
        return None
    try:
        with tempfile.TemporaryDirectory(prefix="coverage_run_") as td:
            data_file = Path(td) / ".coverage"
            out_json = Path(td) / "coverage.json"
            env = __import__("os").environ.copy()
            env["PYTHONPATH"] = str((root / "src").resolve())
            run = subprocess.run(
                [sys.executable, "-m", "coverage", "run",
                 "--source=src", f"--data-file={data_file}",
                 "-m", "pytest", "-q", "--disable-warnings"],
                cwd=root, env=env, capture_output=True, text=True, timeout=600,
            )
            rep = subprocess.run(
                [sys.executable, "-m", "coverage", "json",
                 f"--data-file={data_file}", "-o", str(out_json)],
                cwd=root, env=env, capture_output=True, text=True, timeout=120,
            )
            if run.returncode != 0 or rep.returncode != 0 or not out_json.exists():
                return None
            data = json.loads(out_json.read_text(encoding="utf-8"))
            files = data.get("files") or {}
            per_target: dict[str, float | None] = {}
            for tid, spec in CRITICAL_TARGETS.items():
                prefix = spec["path"].replace("\\", "/")
                matched = []
                for rel, info in files.items():
                    norm = str(rel).replace("\\", "/")
                    if norm.startswith(prefix) and norm.endswith(".py"):
                        summary = info.get("summary") or {}
                        matched.append((
                            float(summary.get("covered_lines") or 0),
                            float(summary.get("num_statements") or 0),
                        ))
                if matched:
                    cov = sum(c for c, _ in matched)
                    stmts = sum(s for _, s in matched)
                    per_target[tid] = round(100.0 * cov / stmts, 2) if stmts else None
                else:
                    per_target[tid] = None
            return {"critical": per_target}
    except Exception:  # noqa: BLE001
        return None


def measure_coverage(root: str | Path = ".") -> dict[str, Any]:
    root_p = Path(root)
    tests = _discover_tests(root_p)
    cov = _measure_with_coverage(root_p)
    available = cov is not None
    critical: dict[str, Any] = {}
    for tid, spec in CRITICAL_TARGETS.items():
        fallback = _fallback_for_target(root_p, spec, tests)
        pct = None
        if available and cov is not None:
            pct = (cov.get("critical") or {}).get(tid)
        critical[tid] = {
            "path": spec["path"],
            "kind": spec["kind"],
            "coverage_pct": pct,
            "coverage_status": "available" if pct is not None else "unavailable",
            "fallback": fallback,
        }
    source_files = [
        p for p in (root_p / "src").rglob("*.py") if p.is_file()
    ] if (root_p / "src").exists() else []
    return {
        "coverage_available": available,
        "coverage_status": "available" if available else "unavailable",
        "backend": "coverage.py" if available else "declared_static_fallback",
        "fallback_declared": False if available else True,
        "critical_modules": critical,
        "overall": {
            "n_test_files": len(tests),
            "n_test_functions": sum(t["n_tests"] for t in tests),
            "n_source_modules": len(source_files),
            "n_source_code_lines": sum(_code_lines(p) for p in source_files),
        },
        "test_files": [
            {"path": t["path"], "n_tests": t["n_tests"], "bytes": t["bytes"]}
            for t in tests
        ],
    }


def build_coverage_baseline(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    measured = measure_coverage(root)
    report = {
        "schema_version": COVERAGE_BASELINE_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T76 (Passo 57)",
        "coverage_available": measured["coverage_available"],
        "coverage_status": measured["coverage_status"],
        "backend": measured["backend"],
        "fallback_declared": measured["fallback_declared"],
        "fallback_note": (
            "coverage.py ausente neste ambiente; fallback declarado e honesto: "
            "contagem de modulos/linhas e funcoes de teste por arquivo; NAO e "
            "cobertura de linha executada"
            if not measured["coverage_available"] else
            "coverage.py disponivel; cobertura por alvo critico"
        ),
        "guard_policy": {
            "drop_threshold_pp": 0.0,
            "rule": "queda > 0 p.p. em cobertura medida de modulo critico "
                    "(coverage.py) ou queda nas contagens fallback dos alvos "
                    "criticos falha o teste; sem meta absoluta",
            "critical_targets": list(CRITICAL_TARGETS),
            "coverage_metric": "statement coverage % (coverage.py) when "
                               "available; fallback counts otherwise",
        },
        "critical_modules": measured["critical_modules"],
        "overall": measured["overall"],
        "test_files": measured["test_files"],
        "note": "D-T76: baseline congelada; sem rede; nao exige meta absoluta; "
                "regressao em modulo critico falha.",
    }
    return report


def check_coverage_regression(
    current: dict[str, Any], baseline: dict[str, Any],
    *, drop_threshold_pp: float = 0.0,
) -> list[str]:
    issues: list[str] = []
    if baseline.get("schema_version") != COVERAGE_BASELINE_SCHEMA_VERSION:
        issues.append(f"baseline schema invalido: {baseline.get('schema_version')!r}")
    base_crit = dict(baseline.get("critical_modules") or {})
    cur_crit = dict(current.get("critical_modules") or {})
    for target, base_info in base_crit.items():
        cur_info = cur_crit.get(target)
        if not isinstance(cur_info, dict):
            issues.append(f"modulo critico ausente na medicao atual: {target}")
            continue
        base_pct = base_info.get("coverage_pct")
        cur_pct = cur_info.get("coverage_pct")
        if isinstance(base_pct, (int, float)):
            if not isinstance(cur_pct, (int, float)):
                issues.append(f"cobertura indisponivel para modulo critico: {target}")
                continue
            drop = float(base_pct) - float(cur_pct)
            if drop > float(drop_threshold_pp):
                issues.append(
                    f"queda de cobertura em {target}: {base_pct}% -> "
                    f"{cur_pct}% (-{drop:.2f} p.p. > {drop_threshold_pp} p.p.)"
                )
        else:
            base_fb = (base_info.get("fallback") or {})
            cur_fb = (cur_info.get("fallback") or {})
            for field in ("n_tests_referencing", "n_test_files_referencing"):
                b = int(base_fb.get(field) or 0)
                c = int(cur_fb.get(field) or 0)
                if c < b:
                    issues.append(
                        f"regressao fallback em {target}.{field}: {b} -> {c}"
                    )
    return issues


__all__ = [
    "COVERAGE_BASELINE_SCHEMA_VERSION",
    "COVERAGE_PATH",
    "CRITICAL_TARGETS",
    "build_coverage_baseline",
    "check_coverage_regression",
    "measure_coverage",
]
