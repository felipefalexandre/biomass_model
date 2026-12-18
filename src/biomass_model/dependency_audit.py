"""Auditoria de dependencias/supply chain sem rede (D-T73, Passo 53).

Inventaria pacotes importados pelo codigo do projeto (src/ e tools/) versus
instalados no runtime, compara com environment_lock_v1.json (intocado) e
registra que varredura CVE exige rede/decisao do dono (item externo
CVE-SCAN em open_decisions_v2). Nao instala/atualiza nada e nao usa rede.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path
from typing import Any, Callable

DEPENDENCY_AUDIT_SCHEMA_VERSION = "dependency_audit_v1"
LOCK_PATH = "data/reference/environment_lock_v1.json"
LOCK_EXPECTED_SHA256 = (
    "374e369f69c11455b6055842d689de523d97f5a76c886177bd1cfee931b79a15"
)
GUARDED_SOURCES = (
    "src/biomass_model/dependency_audit.py",
    "tools/dependency_audit.py",
)

DIST_FALLBACK = {
    "sklearn": "scikit-learn",
    "yaml": "PyYAML",
    "PIL": "Pillow",
    "cv2": "opencv-python",
    "netCDF4": "netCDF4",
    "pystac_client": "pystac-client",
    "planetary_computer": "planetary-computer",
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stdlib() -> set[str]:
    return set(getattr(sys, "stdlib_module_names", set()))


def scan_project_imports(root: str | Path = ".") -> list[str]:
    root_p = Path(root)
    modules: set[str] = set()
    for base in ("src", "tools"):
        folder = root_p / base
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*.py")):
            try:
                tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        modules.add(alias.name.split(".")[0])
                elif (
                    isinstance(node, ast.ImportFrom)
                    and node.level == 0 and node.module
                ):
                    modules.add(node.module.split(".")[0])
    std = _stdlib()
    return sorted(
        m for m in modules
        if m not in std and m not in {"biomass_model", "__future__"}
    )


def source_guard_errors(
    paths: list[str | Path], *, root: str | Path | None = None,
) -> list[str]:
    """Guarda estatica: Dependency audit nao pode instalar nem usar rede."""
    issues: list[str] = []
    root_p = Path(root) if root is not None else None
    forbidden_strings = (
        "pi" "p install", "http" "://", "https" "://", "requests" ".",
        "url" "lib", "socket" ".", "cur" "l ", "wg" "et ",
    )
    forbidden_imports = {"sub" "process", "requests", "url" "lib",
                         "socket", "http", "httpx", "aiohttp", "os"}
    for raw in paths:
        path = Path(raw)
        if not path.is_absolute() and root_p is not None:
            path = root_p / path
        if not path.exists():
            issues.append(f"fonte guardada ausente: {path}")
            continue
        text = path.read_text(encoding="utf-8-sig")
        lowered = text.lower()
        for token in forbidden_strings:
            if token in lowered:
                issues.append(f"token proibido em {path.name}: {token!r}")
        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            issues.append(f"fonte invalida {path.name}: {exc}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in forbidden_imports:
                        issues.append(
                            f"import proibido em {path.name}: {alias.name}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in forbidden_imports:
                    issues.append(
                        f"import proibido em {path.name}: {node.module}"
                    )
        # chamadas subprocess/os.system/exec com 'pip'
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = ""
                if isinstance(func, ast.Attribute):
                    name = func.attr
                elif isinstance(func, ast.Name):
                    name = func.id
                if name in {"run", "Popen", "call", "system", "execv",
                            "check_call", "check_output"}:
                    issues.append(
                        f"chamada de processo proibida em {path.name}: {name}"
                    )
    return issues


def _default_distributions() -> dict[str, list[str]]:
    try:
        return {
            str(k): list(v) for k, v in
            importlib.metadata.packages_distributions().items()
        }
    except Exception:  # noqa: BLE001
        return {}


def _default_version(distribution: str) -> str | None:
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def compare_dependencies(
    imported_modules: list[str],
    lock_packages: dict[str, str],
    *,
    distributions_map: dict[str, list[str]] | None = None,
    runtime_version: Callable[[str], str | None] | None = None,
) -> dict[str, Any]:
    """Compara imports do projeto e pacotes do lock com versoes do runtime."""
    dist_map = distributions_map if distributions_map is not None else _default_distributions()
    resolver = runtime_version or _default_version
    imports_out = []
    missing_imports: list[str] = []
    runtime_mismatch: list[dict[str, Any]] = []
    lock_packages_present = 0
    for module in sorted(set(imported_modules)):
        distributions = list(dist_map.get(module) or [])
        if not distributions and module in DIST_FALLBACK:
            distributions = [DIST_FALLBACK[module]]
        if not distributions:
            distributions = [module]
        versions = {dist: resolver(dist) for dist in distributions}
        present = any(v is not None for v in versions.values())
        in_lock = any(dist in lock_packages for dist in distributions)
        lock_version = next(
            (lock_packages[d] for d in distributions if d in lock_packages),
            None,
        )
        if not present:
            missing_imports.append(module)
        imports_out.append({
            "module": module,
            "distributions": distributions,
            "installed_versions": versions,
            "present": present,
            "in_lock": in_lock,
            "lock_version": lock_version,
        })
    lock_out = []
    for dist, locked in sorted(lock_packages.items()):
        actual = resolver(dist)
        ok = actual == locked
        if actual is not None:
            lock_packages_present += 1
        if actual is None or not ok:
            runtime_mismatch.append({
                "distribution": dist, "lock_version": locked,
                "runtime_version": actual,
                "reason": "missing_runtime" if actual is None else "version_mismatch",
            })
        lock_out.append({
            "distribution": dist,
            "lock_version": locked,
            "runtime_version": actual,
            "present_runtime": actual is not None,
            "matches_lock": bool(ok),
        })
    checks = {
        "all_project_imports_installed": len(missing_imports) == 0,
        "lock_packages_present": lock_packages_present == len(lock_packages),
        "lock_versions_match_runtime": len(runtime_mismatch) == 0,
    }
    status = "ok" if all(checks.values()) else "drift"
    return {
        "status": status,
        "checks": checks,
        "imports": imports_out,
        "lock_packages": lock_out,
        "missing_imports": sorted(missing_imports),
        "runtime_mismatches": runtime_mismatch,
        "imports_not_in_lock": sorted(
            i["module"] for i in imports_out if not i["in_lock"]
        ),
        "n_imports": len(imports_out),
        "n_imports_installed": sum(1 for i in imports_out if i["present"]),
        "n_lock_packages": len(lock_out),
        "n_imports_not_in_lock": sum(
            1 for i in imports_out if not i["in_lock"]
        ),
    }


def build_dependency_audit(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    lock_file = root_p / LOCK_PATH
    lock_sha = _sha256(lock_file)
    lock = json.loads(lock_file.read_text(encoding="utf-8"))
    lock_packages = dict(
        (lock.get("environment") or {}).get("packages") or {}
    )
    imports = scan_project_imports(root_p)
    state = compare_dependencies(imports, lock_packages)
    guard_errors = source_guard_errors(
        [root_p / rel for rel in GUARDED_SOURCES]
    )
    lock_hash_ok = bool(
        lock_sha == LOCK_EXPECTED_SHA256
        and lock.get("schema_version") == "environment_lock_v1"
    )
    checks = {
        "lock_hash_ok": lock_hash_ok,
        "lock_schema_ok": lock.get("schema_version") == "environment_lock_v1",
        **state["checks"],
        "source_guard_ok": len(guard_errors) == 0,
    }
    status = "ok" if all(checks.values()) else "drift"
    report = {
        "schema_version": DEPENDENCY_AUDIT_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T73 (Passo 53)",
        "mode": "offline_supply_chain_audit",
        "status": status,
        "checks": checks,
        "lock": {
            "path": LOCK_PATH,
            "sha256": lock_sha,
            "expected_sha256": LOCK_EXPECTED_SHA256,
            "bytes": int(lock_file.stat().st_size),
            "schema_version": lock.get("schema_version"),
            "untouched": True,
            "packages": lock_packages,
        },
        "project_imports": state["imports"],
        "lock_packages": state["lock_packages"],
        "counts": {
            "n_imports": state["n_imports"],
            "n_imports_installed": state["n_imports_installed"],
            "n_missing_imports": len(state["missing_imports"]),
            "n_lock_packages": state["n_lock_packages"],
            "n_runtime_mismatches": len(state["runtime_mismatches"]),
            "n_imports_not_in_lock": state["n_imports_not_in_lock"],
        },
        "missing_imports": state["missing_imports"],
        "runtime_mismatches": state["runtime_mismatches"],
        "imports_not_in_lock": state["imports_not_in_lock"],
        "source_guard": {
            "ok": len(guard_errors) == 0,
            "errors": guard_errors,
            "guarded_sources": list(GUARDED_SOURCES),
            "rule": "sem instalar pacotes, sem rede ou processos na auditoria",
        },
        "cve_scan_policy": {
            "executed": False,
            "requires_network": True,
            "owner_decision_required": True,
            "open_decisions_v2_item": "CVE-SCAN",
            "open_decisions_class": "external",
            "note": "varredura de vulnerabilidade/CVE exige rede/ferramenta "
                    "externa e decisao do dono; registrada como item externo "
                    "CVE-SCAN em open_decisions_v2; nao executada neste lote",
        },
        "network_used": False,
        "installed_or_updated": False,
        "note": "D-T73: auditoria offline; environment_lock intocado; "
                "nenhuma instalacao/atualizacao; CVE permanece externo.",
    }
    issues = validate_dependency_audit(report, root_p)
    if issues:
        raise ValueError("dependency_audit invalido: " + "; ".join(issues))
    return report


def validate_dependency_audit(
    report: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if report.get("schema_version") != DEPENDENCY_AUDIT_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {report.get('schema_version')!r}")
    if report.get("network_used") is not False:
        issues.append("auditoria nao pode usar rede")
    if report.get("installed_or_updated") is not False:
        issues.append("auditoria nao pode instalar/atualizar pacotes")
    cve = report.get("cve_scan_policy") or {}
    if cve.get("executed") is not False or cve.get("requires_network") is not True:
        issues.append("CVE scan deve permanecer nao executado/exigir rede")
    lock_info = report.get("lock") or {}
    actual = _sha256(root_p / str(lock_info.get("path") or LOCK_PATH))
    if actual is not None and actual != lock_info.get("sha256"):
        issues.append("hash do lock divergente na auditoria")
    if actual is not None and actual != LOCK_EXPECTED_SHA256:
        issues.append("environment_lock_v1 alterado")
    guard = report.get("source_guard") or {}
    if guard.get("ok") is not True or guard.get("errors"):
        issues.append("guarda estatica de fonte falhou")
    checks = dict(report.get("checks") or {})
    if report.get("status") == "ok" and not all(checks.values()):
        issues.append("status ok com check falso")
    if report.get("status") not in {"ok", "drift"}:
        issues.append(f"status invalido: {report.get('status')!r}")
    if report.get("status") == "drift" and not (
        report.get("missing_imports") or report.get("runtime_mismatches")
        or not all(checks.values())
    ):
        issues.append("drift sem causa listada")
    return issues


__all__ = [
    "DEPENDENCY_AUDIT_SCHEMA_VERSION",
    "DIST_FALLBACK",
    "GUARDED_SOURCES",
    "LOCK_EXPECTED_SHA256",
    "LOCK_PATH",
    "build_dependency_audit",
    "compare_dependencies",
    "scan_project_imports",
    "source_guard_errors",
    "validate_dependency_audit",
]
