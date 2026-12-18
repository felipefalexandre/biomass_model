"""Politica de CI somente leitura (D-T61, Passo 40).

O CI e o runner local executam apenas leitura: lint basico sem reformatar,
pytest com junit em ``data/processed/``, guardas de processo e verificadores.
Nunca ha intake real, retreino, promocao, download externo, ``git push`` ou
escrita em ``data/reference/``. Qualquer falha trava (fail-closed).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

CI_POLICY_SCHEMA_VERSION = "ci_policy_v1"
DEFAULT_JUNIT_TARGET = "data/processed/junit_ci_local.xml"
DEFAULT_SUMMARY_TARGET = "data/processed/ci_local_summary.json"

# Tokens proibidos em comandos de CI (comparados em minusculas).
FORBIDDEN_COMMAND_TOKENS = (
    "git push",
    "curl ",
    "wget ",
    "http://",
    "https://",
    "pip install",
    "requests.",
    "urllib",
    "socket.",
)


def validate_junit_target(path: str | Path, *, root: str | Path = ".") -> str:
    """Valida que o alvo do junit/artefato de CI esta em data/processed."""
    root_p = Path(root).resolve()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root_p / candidate
    resolved = candidate.resolve()
    processed = (root_p / "data" / "processed").resolve()
    try:
        resolved.relative_to(processed)
    except ValueError as exc:
        raise ValueError(
            f"alvo de CI deve ficar em data/processed/: {path}"
        ) from exc
    if resolved.suffix.lower() != ".xml":
        raise ValueError(f"alvo junit deve ser .xml: {path}")
    return resolved.relative_to(root_p).as_posix()


def validate_ci_plan(stages: list[dict[str, Any]]) -> None:
    """Valida plano de CI fail-closed (sem escrita em reference/rede/push)."""
    if not stages:
        raise ValueError("plano de CI vazio")
    has_junit = False
    for index, stage in enumerate(stages):
        name = str(stage.get("name") or f"stage_{index}")
        if stage.get("writes_reference") is not False:
            raise ValueError(f"stage {name}: escrita em data/reference proibida")
        if stage.get("network") is not False:
            raise ValueError(f"stage {name}: chamada de rede proibida")
        if stage.get("git_push") is not False:
            raise ValueError(f"stage {name}: git push proibido")
        command = str(stage.get("command") or "")
        lowered = command.lower()
        for token in FORBIDDEN_COMMAND_TOKENS:
            if token in lowered:
                raise ValueError(f"stage {name}: token proibido {token!r}")
        writes = [str(w).replace("\\", "/") for w in (stage.get("writes") or [])]
        for target in writes:
            if not target.startswith("data/processed/"):
                raise ValueError(
                    f"stage {name}: escrita fora de data/processed: {target}"
                )
        if stage.get("produces_junit") is True:
            has_junit = True
            junit_target = str(stage.get("junit_target") or "")
            if not junit_target.replace("\\", "/").startswith("data/processed/"):
                raise ValueError(
                    f"stage {name}: junit deve ficar em data/processed/"
                )
    if not has_junit:
        raise ValueError("plano de CI sem etapa geradora de junit")


def build_ci_plan(
    junit_target: str = DEFAULT_JUNIT_TARGET,
    *,
    with_integrity: bool = False,
    with_coverage: bool = False,
) -> list[dict[str, Any]]:
    """Monta o plano de stages do CI somente leitura."""
    target = str(junit_target).replace("\\", "/")
    stages: list[dict[str, Any]] = [
        {
            "name": "lint_ast",
            "kind": "internal",
            "command": "internal:lint_ast (ast.parse em src/tools/tests; sem escrita)",
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        },
        {
            "name": "pytest_junit",
            "kind": "subprocess",
            "command": (
                "python -m pytest --junitxml=%s -q --disable-warnings"
                % target
            ),
            "writes": [target],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": True,
            "junit_target": target,
        },
        {
            "name": "process_guards",
            "kind": "subprocess",
            "command": (
                "python -m pytest tests/test_process_guards.py "
                "-q --disable-warnings"
            ),
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        },
        {
            "name": "verify_environment_lock",
            "kind": "subprocess",
            "command": (
                "python tools/check_environment_lock.py "
                "--lock data/reference/environment_lock_v1.json"
            ),
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        },
        {
            "name": "verify_master_index",
            "kind": "subprocess",
            "command": "python tools/build_master_index.py --verify",
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        },
        {
            "name": "verify_runbook",
            "kind": "subprocess",
            "command": "python tools/build_runbook.py --verify",
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        },
        {
            "name": "audit_g7_check_only",
            "kind": "subprocess",
            "command": "python tools/audit_g7_traceability.py --check-only",
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        },
    ]
    if with_integrity:
        stages.append({
            "name": "integrity_monitor",
            "kind": "subprocess",
            "command": "python tools/integrity_monitor.py --check-only",
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        })
    if with_coverage:
        stages.append({
            "name": "coverage_baseline",
            "kind": "subprocess",
            "command": "python tools/coverage_baseline.py --verify",
            "writes": [],
            "writes_reference": False,
            "network": False,
            "git_push": False,
            "produces_junit": False,
            "junit_target": None,
        })
    validate_ci_plan(stages)
    return stages


__all__ = [
    "CI_POLICY_SCHEMA_VERSION",
    "DEFAULT_JUNIT_TARGET",
    "DEFAULT_SUMMARY_TARGET",
    "FORBIDDEN_COMMAND_TOKENS",
    "build_ci_plan",
    "validate_ci_plan",
    "validate_junit_target",
]
