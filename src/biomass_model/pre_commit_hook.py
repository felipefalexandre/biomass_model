"""Hook local opcional de pre-commit (D-T69, Passo 49).

Contraponto ao GHA bloqueado (D-T61b): executa verificacoes rapidas
(<1 min, fail-closed), sem rodar a suite completa (isso e do CI local), sem
rede e sem escrever em data/reference/. Instalacao nunca forcada: detecta
hook pre-existente e recusa sobrescrever.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .docs_index import validate_docs_index
from .process_guards import (
    check_baseline_consistency,
    check_documented_hashes,
    check_docs135_uniqueness,
    check_g7_coverage,
    latest_g7_index_path,
    latest_junit_path,
)

HOOK_MARKER = "biomass_model pre-commit hook (D-T69)"
HOOK_SCRIPT = (
    "#!/bin/sh\n"
    f"# {HOOK_MARKER}\n"
    "python tools/pre_commit_check.py || exit $?\n"
)
DEFAULT_SUBPROCESS_COMMANDS: list[tuple[str, list[str]]] = [
    ("process_guards", ["-m", "pytest", "tests/test_process_guards.py",
                        "-q", "--disable-warnings"]),
    ("docs_index_verify", ["tools/build_docs_index.py", "--verify"]),
    ("environment_lock", ["tools/check_environment_lock.py", "--lock",
                          "data/reference/environment_lock_v1.json"]),
    ("master_index_verify", ["tools/build_master_index.py", "--verify"]),
    ("runbook_verify", ["tools/build_runbook.py", "--verify"]),
    ("g7_audit_check_only", ["tools/audit_g7_traceability.py",
                             "--check-only"]),
]


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_direct_guards(root: str | Path = ".") -> dict[str, Any]:
    root_p = Path(root)
    checks: list[dict[str, Any]] = []

    docs135 = root_p / "docs" / "135_decisions_p_passo10.md"
    if docs135.exists():
        issues = check_docs135_uniqueness(
            docs135.read_text(encoding="utf-8", errors="replace")
        )
    else:
        issues = ["docs/135 ausente"]
    checks.append({"name": "docs135_uniqueness",
                   "status": "ok" if not issues else "failed",
                   "issues": issues})

    index_path = latest_g7_index_path(root_p)
    if index_path is None:
        issues = ["indice G7 ausente"]
    else:
        issues = check_g7_coverage(root_p, index_path)
    checks.append({"name": "g7_coverage",
                   "status": "ok" if not issues else "failed",
                   "issues": issues, "index": index_path.as_posix()
                   if index_path else None})

    issues = check_documented_hashes(root_p)
    checks.append({"name": "documented_hashes",
                   "status": "ok" if not issues else "failed",
                   "issues": issues})

    docs_index = root_p / "docs" / "169_docs_index_consolidation.md"
    if docs_index.exists():
        issues = validate_docs_index(
            docs_index.read_text(encoding="utf-8", errors="replace"),
            root_p / "docs",
        )
    else:
        issues = ["docs/169 ausente"]
    checks.append({"name": "docs_index",
                   "status": "ok" if not issues else "failed",
                   "issues": issues})

    junit = latest_junit_path(root_p)
    docs130 = root_p / "docs" / "130_development_unblock_roadmap.md"
    baseline_issues: list[str] = []
    if junit is not None and docs130.exists():
        baseline_issues = check_baseline_consistency(
            docs130.read_text(encoding="utf-8", errors="replace"), junit
        )
    checks.append({"name": "baseline_consistency",
                   "status": "ok" if not baseline_issues else "failed",
                   "issues": baseline_issues})
    return {
        "status": "ok" if all(c["status"] == "ok" for c in checks) else "failed",
        "checks": checks,
    }


def _run_command(root_p: Path, name: str, argv: list[str]) -> dict[str, Any]:
    env = dict(os.environ)
    src = str((root_p / "src").resolve())
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = src + (os.pathsep + current if current else "")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if argv and argv[0] == "-m":
        cmd = [sys.executable, *argv]
    else:
        cmd = [sys.executable, *argv]
    completed = subprocess.run(
        cmd, cwd=root_p, env=env, capture_output=True, text=True, timeout=55,
    )
    output = ((completed.stdout or "") + "\n" + (completed.stderr or "")).strip()
    return {
        "name": name,
        "status": "ok" if completed.returncode == 0 else "failed",
        "returncode": int(completed.returncode),
        "tail": output.splitlines()[-5:],
    }


def run_pre_commit_checks(
    root: str | Path = ".", *, direct_only: bool = False,
) -> dict[str, Any]:
    root_p = Path(root).resolve()
    started = time.monotonic()
    direct = run_direct_guards(root_p)
    checks: list[dict[str, Any]] = list(direct["checks"])
    if direct["status"] == "ok" and not direct_only:
        for name, argv in DEFAULT_SUBPROCESS_COMMANDS:
            result = _run_command(root_p, name, argv)
            checks.append(result)
            if result["status"] != "ok":
                break
    elapsed = round(time.monotonic() - started, 3)
    ok = bool(checks) and all(c.get("status") == "ok" for c in checks)
    return {
        "schema_version": "pre_commit_check_v1",
        "ticket": "D-T69 (Passo 49)",
        "mode": "direct_only" if direct_only else "quick_checks",
        "status": "ok" if ok else "failed",
        "elapsed_seconds": elapsed,
        "full_suite_executed": False,
        "network_used": False,
        "writes_reference": False,
        "n_checks": len(checks),
        "checks": checks,
        "note": "Hook opcional rapido (<1 min); suite completa e do CI local "
                "somente leitura; instalacao nunca forcada.",
    }


def install_git_hook(root: str | Path = ".") -> dict[str, Any]:
    root_p = Path(root).resolve()
    hooks = root_p / ".git" / "hooks"
    target = hooks / "pre-commit"
    if target.exists():
        return {
            "status": "exists_not_overwritten",
            "target": target.as_posix(),
            "sha256": _sha256(target),
            "overwrote": False,
            "message": "hook pre-existente detectado; nada foi sobrescrito",
        }
    if not (root_p / ".git").exists():
        return {
            "status": "no_git_dir",
            "target": target.as_posix(),
            "overwrote": False,
        }
    hooks.mkdir(parents=True, exist_ok=True)
    target.write_text(HOOK_SCRIPT, encoding="utf-8", newline="\n")
    return {
        "status": "installed",
        "target": target.as_posix(),
        "sha256": _sha256(target),
        "overwrote": False,
        "message": "hook local opcional instalado; remover/editar manualmente "
                   "quando desejado",
    }


__all__ = [
    "DEFAULT_SUBPROCESS_COMMANDS",
    "HOOK_MARKER",
    "HOOK_SCRIPT",
    "install_git_hook",
    "run_direct_guards",
    "run_pre_commit_checks",
]
