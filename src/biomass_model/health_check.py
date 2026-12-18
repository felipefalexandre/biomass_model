"""Health check operacional unico (D-T78, Passo 59).

Consolida em modo check-only: plano/CI local (sem pytest completo por padrao;
--full opcional), hook/11 guardas, integrity monitor, lock, dependency audit,
master index, runbook, G7 --check-only, dataset card, open decisions e gate
closure gaps. Saida health_check_v1.json com status, checks e
no_change_no_new_status (so regrava em mudanca).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

from .ci_policy import build_ci_plan, validate_ci_plan
from .pre_commit_hook import run_pre_commit_checks

HEALTH_SCHEMA_VERSION = "health_check_v1"
HEALTH_PATH = "data/reference/validation/health_check_v1.json"
DEFAULT_CHECK_NAMES = [
    "ci_local_plan", "pre_commit_hook", "integrity_monitor",
    "environment_lock", "dependency_audit", "master_index", "runbook",
    "g7_audit", "dataset_card", "open_decisions", "gate_closure_gaps",
]


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_sha(payload: Any) -> str:
    data = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, default=str,
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _env(root: Path) -> dict[str, str]:
    env = dict(os.environ)
    src = str((root / "src").resolve())
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = src + (os.pathsep + current if current else "")
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _run_json_check(
    root: Path, name: str, argv: list[str], *,
    require_ok_field: str = "status",
    require_audit_ok: bool = False,
) -> tuple[str, dict[str, Any]]:
    script = root / argv[0]
    cmd = [sys.executable, str(script), *argv[1:]]
    completed = subprocess.run(
        cmd, cwd=root, env=_env(root), capture_output=True, text=True,
        timeout=110,
    )
    stdout = (completed.stdout or "").strip()
    payload = None
    try:
        start = stdout.find("{")
        if start >= 0:
            payload = json.loads(stdout[start:])
    except json.JSONDecodeError:
        payload = None
    ok = bool(completed.returncode == 0 and isinstance(payload, dict)
              and payload.get(require_ok_field) == "ok")
    if require_audit_ok:
        ok = bool(ok and payload.get("audit_status") == "ok")
    return name, {
        "status": "ok" if ok else "failed",
        "returncode": int(completed.returncode),
        "reported_status": payload.get(require_ok_field)
        if isinstance(payload, dict) else None,
        "issues": [] if ok else [(stdout or (completed.stderr or ""))[-500:]],
    }


def _ci_local_plan_check(root: Path, full: bool) -> tuple[str, dict[str, Any]]:
    try:
        plan = build_ci_plan()
        validate_ci_plan(plan)
    except Exception as exc:  # noqa: BLE001
        return "ci_local_plan", {
            "status": "failed", "issues": [f"{type(exc).__name__}: {exc}"],
        }
    if not full:
        return "ci_local_plan", {
            "status": "ok",
            "full_suite_executed": False,
            "n_default_stages": len(plan),
            "stages": [s["name"] for s in plan],
        }
    junit_target = root / "data/processed/health_check_junit.xml"
    junit_target.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, str(root / "tools" / "ci_local.py"),
        "--junitxml", "data/processed/health_check_junit.xml",
        "--with-integrity", "--with-coverage",
    ]
    completed = subprocess.run(
        cmd, cwd=root, env=_env(root), capture_output=True, text=True,
        timeout=110,
    )
    return "ci_local_plan", {
        "status": "ok" if completed.returncode == 0 else "failed",
        "full_suite_executed": True,
        "returncode": int(completed.returncode),
        "issues": [] if completed.returncode == 0 else [
            ((completed.stdout or "") + (completed.stderr or ""))[-500:]
        ],
    }


def _pre_commit_check(root: Path) -> tuple[str, dict[str, Any]]:
    result = run_pre_commit_checks(root, direct_only=False)
    issues = [
        f"{c.get('name')}: {c.get('issues') or c.get('tail') or 'failed'}"
        for c in result.get("checks", []) if c.get("status") != "ok"
    ]
    return "pre_commit_hook", {
        "status": result.get("status"),
        "n_checks": result.get("n_checks"),
        "issues": issues,
    }


def _default_checkers(full: bool) -> list[tuple[str, Callable[[Path], tuple[str, dict]]]]:
    return [
        ("ci_local_plan", lambda root: _ci_local_plan_check(root, full)),
        ("pre_commit_hook", _pre_commit_check),
        ("integrity_monitor", lambda root: _run_json_check(
            root, "integrity_monitor",
            ["tools/integrity_monitor.py", "--check-only"],
        )),
        ("environment_lock", lambda root: _run_json_check(
            root, "environment_lock",
            ["tools/check_environment_lock.py", "--lock",
             "data/reference/environment_lock_v1.json"],
        )),
        ("dependency_audit", lambda root: _run_json_check(
            root, "dependency_audit",
            ["tools/dependency_audit.py", "--verify"],
            require_audit_ok=True,
        )),
        ("master_index", lambda root: _run_json_check(
            root, "master_index",
            ["tools/build_master_index.py", "--verify"],
        )),
        ("runbook", lambda root: _run_json_check(
            root, "runbook", ["tools/build_runbook.py", "--verify"],
        )),
        ("g7_audit", lambda root: _run_json_check(
            root, "g7_audit",
            ["tools/audit_g7_traceability.py", "--check-only"],
        )),
        ("dataset_card", lambda root: _run_json_check(
            root, "dataset_card",
            ["tools/build_dataset_card.py", "--verify"],
        )),
        ("open_decisions", lambda root: _run_json_check(
            root, "open_decisions",
            ["tools/triage_open_decisions.py", "--verify"],
        )),
        ("gate_closure_gaps", lambda root: _run_json_check(
            root, "gate_closure_gaps",
            ["tools/gate_closure_gaps.py", "--verify"],
        )),
    ]


def run_health_check(
    root: str | Path = ".", *, full: bool = False,
    checkers: list[tuple[str, Callable[[Path], tuple[str, dict]]]] | None = None,
    date: str = "2026-12-18", out_path: str | Path | None = None,
    write: bool = True,
) -> dict[str, Any]:
    root_p = Path(root).resolve()
    provided = list(checkers) if checkers is not None else _default_checkers(full)
    checks: list[dict[str, Any]] = []
    for entry in provided:
        name, func = entry
        try:
            returned = func(root_p)
            if isinstance(returned, tuple) and len(returned) == 2 and isinstance(
                returned[1], dict
            ):
                returned_name, result = returned
                if returned_name:
                    name = str(returned_name)
                item = {"name": name, **dict(result)}
            elif isinstance(returned, dict):
                item = {"name": name, **dict(returned)}
            else:
                raise TypeError(f"check {name} retornou {type(returned).__name__}")
        except Exception as exc:  # noqa: BLE001
            item = {
                "name": name, "status": "failed",
                "issues": [f"{type(exc).__name__}: {exc}"],
            }
        checks.append(item)
    failed = [c["name"] for c in checks if c.get("status") != "ok"]
    status = "ok" if checks and not failed else "failed"
    fingerprint = _canonical_sha({
        "full": bool(full),
        "checks": [{"name": c["name"], "status": c.get("status")}
                   for c in checks],
    })
    report = {
        "schema_version": HEALTH_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T78 (Passo 59)",
        "mode": "health_check_single_command",
        "status": status,
        "full": bool(full),
        "n_checks": len(checks),
        "checks": checks,
        "failed_checks": failed,
        "state_fingerprint": fingerprint,
        "no_change_rule": "mesmo state_fingerprint e status -> "
                          "no_change_no_new_status (nao regrava)",
        "default_full_suite": False,
        "note": "D-T78: health check consolidado; default sem pytest "
                "completo (<2 min); --full inclui CI local; nenhum dado/"
                "portao alterado; 0 champion.",
    }
    if write:
        out = Path(out_path) if out_path is not None else (
            root_p / HEALTH_PATH
        )
        if not out.is_absolute():
            out = root_p / out
        if out.exists():
            try:
                old = json.loads(out.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                old = {}
            if (
                old.get("state_fingerprint") == fingerprint
                and old.get("status") == status
            ):
                return {
                    **report,
                    "status_action": "no_change_no_new_status",
                    "wrote": False,
                    "out_path": out.as_posix(),
                    "out_sha256": _sha256(out),
                }
            report["status_action"] = "update_status_new_version"
        else:
            report["status_action"] = "initial_status"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                       encoding="utf-8")
        report["wrote"] = True
        report["out_path"] = out.as_posix()
        report["out_sha256"] = _sha256(out)
    else:
        report["status_action"] = "check_only"
        report["wrote"] = False
    return report


__all__ = [
    "DEFAULT_CHECK_NAMES",
    "HEALTH_PATH",
    "HEALTH_SCHEMA_VERSION",
    "run_health_check",
]
