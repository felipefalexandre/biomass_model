"""Runner local de CI somente leitura (D-T61, Passo 40).

Executa o mesmo escopo do CI read-only local (fallback sem GHA, D-T61b): lint basico (AST, sem
reformatar), pytest completo com junit em data/processed/, guardas de
processo e verificadores (lock, indice mestre, runbook, auditoria G7 em modo
checagem sem regravar). Nao executa intake real, retreino, promocao, download
externo, git push nem escrita em data/reference/. Qualquer falha trava.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1] / "src") not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biomass_model.ci_policy import (  # noqa: E402
    CI_POLICY_SCHEMA_VERSION,
    DEFAULT_JUNIT_TARGET,
    DEFAULT_SUMMARY_TARGET,
    build_ci_plan,
    validate_junit_target,
)


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _env(root: Path) -> dict[str, str]:
    env = dict(os.environ)
    src = str((root / "src").resolve())
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = src + (os.pathsep + current if current else "")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return env


def run_lint_ast(root: Path) -> dict:
    """Verifica sintaxe Python sem reformatar nem escrever arquivos."""
    files: list[Path] = []
    for base in ("src", "tools", "tests"):
        folder = root / base
        if folder.exists():
            files.extend(sorted(folder.rglob("*.py")))
    errors: list[str] = []
    for path in files:
        try:
            # utf-8-sig apenas em memoria: BOM legado nao e editado/reformatado
            ast.parse(
                path.read_text(encoding="utf-8-sig"), filename=str(path)
            )
        except SyntaxError as exc:
            errors.append(f"{path.as_posix()}:{exc.lineno}: {exc.msg}")
    return {
        "stage": "lint_ast",
        "status": "ok" if not errors else "failed",
        "files_checked": len(files),
        "errors": errors[:20],
        "reformatted_files": False,
    }


def run_pytest_stage(
    root: Path,
    junit_target: str = DEFAULT_JUNIT_TARGET,
    *,
    extra_args: list[str] | None = None,
) -> dict:
    """Roda pytest com junit em data/processed/ (fail-closed)."""
    rel_target = validate_junit_target(junit_target, root=root)
    target = root / rel_target
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    cmd = [
        sys.executable, "-m", "pytest",
        f"--junitxml={target}",
        "-q", "--disable-warnings",
        *(extra_args or []),
    ]
    completed = subprocess.run(
        cmd, cwd=root, env=_env(root), capture_output=True, text=True,
    )
    tail = (completed.stdout or "").strip().splitlines()[-8:]
    if completed.stderr:
        tail += (completed.stderr or "").strip().splitlines()[-8:]
    return {
        "stage": "pytest_junit",
        "status": "ok" if completed.returncode == 0 and target.exists() else "failed",
        "returncode": int(completed.returncode),
        "junit_target": rel_target,
        "junit_exists": target.exists(),
        "junit_sha256": _sha256(target),
        "tail": tail,
    }


def run_guard_stage(root: Path) -> dict:
    cmd = [
        sys.executable, "-m", "pytest", "tests/test_process_guards.py",
        "-q", "--disable-warnings",
    ]
    completed = subprocess.run(
        cmd, cwd=root, env=_env(root), capture_output=True, text=True,
    )
    return {
        "stage": "process_guards",
        "status": "ok" if completed.returncode == 0 else "failed",
        "returncode": int(completed.returncode),
        "tail": (completed.stdout or "").strip().splitlines()[-5:],
    }


def _run_json_verifier(
    root: Path, stage: str, argv: list[str], *, require_status_key: str = "status",
    expected_status: str = "ok",
) -> dict:
    completed = subprocess.run(
        [sys.executable, *argv], cwd=root, env=_env(root),
        capture_output=True, text=True,
    )
    payload: dict | None = None
    stdout = (completed.stdout or "").strip()
    try:
        start = stdout.find("{")
        if start >= 0:
            payload = json.loads(stdout[start:])
    except json.JSONDecodeError:
        payload = None
    status_value = (payload or {}).get(require_status_key)
    ok = bool(
        completed.returncode == 0 and payload is not None
        and status_value == expected_status
    )
    return {
        "stage": stage,
        "status": "ok" if ok else "failed",
        "returncode": int(completed.returncode),
        "reported_status": status_value,
        "tail": stdout.splitlines()[-6:],
    }


def _check_clean_data(root: Path) -> dict:
    completed = subprocess.run(
        ["git", "status", "--porcelain", "--", "data/"],
        cwd=root, capture_output=True, text=True,
    )
    lines = [line for line in (completed.stdout or "").splitlines() if line.strip()]
    return {
        "stage": "enforce_clean_data",
        "status": "ok" if completed.returncode == 0 and not lines else "failed",
        "returncode": int(completed.returncode),
        "dirty_entries": lines[:20],
    }


def write_summary(path: Path, summary: dict) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return _sha256(path) or ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--junitxml", default=DEFAULT_JUNIT_TARGET)
    parser.add_argument("--summary-json", default=DEFAULT_SUMMARY_TARGET)
    parser.add_argument("--enforce-clean-data", action="store_true")
    parser.add_argument("--with-integrity", action="store_true")
    parser.add_argument("--with-coverage", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    rel_junit = validate_junit_target(args.junitxml, root=root)
    plan = build_ci_plan(
        rel_junit, with_integrity=bool(args.with_integrity),
        with_coverage=bool(args.with_coverage),
    )
    results: list[dict] = []

    lint = run_lint_ast(root)
    results.append(lint)
    if lint["status"] == "ok":
        results.append(run_pytest_stage(root, rel_junit))
        results.append(run_guard_stage(root))
        results.append(_run_json_verifier(
            root, "verify_environment_lock",
            ["tools/check_environment_lock.py",
             "--lock", "data/reference/environment_lock_v1.json"],
        ))
        results.append(_run_json_verifier(
            root, "verify_master_index",
            ["tools/build_master_index.py", "--verify"],
            require_status_key="status", expected_status="ok",
        ))
        results.append(_run_json_verifier(
            root, "verify_runbook",
            ["tools/build_runbook.py", "--verify"],
            require_status_key="status", expected_status="ok",
        ))
        results.append(_run_json_verifier(
            root, "audit_g7_check_only",
            ["tools/audit_g7_traceability.py", "--check-only"],
            require_status_key="status", expected_status="ok",
        ))
        if args.with_integrity:
            results.append(_run_json_verifier(
                root, "integrity_monitor",
                ["tools/integrity_monitor.py", "--check-only"],
                require_status_key="status", expected_status="ok",
            ))
        if args.with_coverage:
            results.append(_run_json_verifier(
                root, "coverage_baseline",
                ["tools/coverage_baseline.py", "--verify"],
                require_status_key="status", expected_status="ok",
            ))
        if args.enforce_clean_data:
            results.append(_check_clean_data(root))
    ok = all(r.get("status") == "ok" for r in results)
    summary = {
        "schema_version": CI_POLICY_SCHEMA_VERSION,
        "ticket": "D-T61 (Passo 40)",
        "mode": "read_only",
        "plan": plan,
        "enforce_clean_data": bool(args.enforce_clean_data),
        "with_integrity": bool(args.with_integrity),
        "with_coverage": bool(args.with_coverage),
        "stages": results,
        "n_stages": len(results),
        "status": "ok" if ok else "failed",
        "writes_reference": False,
        "network_used": False,
        "git_push": False,
        "junit_target": rel_junit,
        "junit_sha256": _sha256(root / rel_junit),
    }
    summary_path = Path(args.summary_json)
    if not summary_path.is_absolute():
        summary_path = root / summary_path
    summary["summary_sha256"] = write_summary(summary_path, summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
