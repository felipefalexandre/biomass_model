"""Viabilidade local profunda de R-18/R-19 (D-T77, Passo 58).

Probe offline, sem download e sem conta: R/Rscript, pacote R sits, presenca
de credenciais/config de cubos (apenas nomes/chaves, nunca valores) e pacotes
de embedding (torch/transformers). Resultados available|absent|unknown,
nunca ok por padrao; available exige comando de evidencia. R-18/R-19
permanecem blocked; nenhum piloto/treino/registry. Atualiza classe em
open_decisions_v3 somente se a classe mudar de fato (neste lote nao muda).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

BACKLOG_V2_SCHEMA_VERSION = "backlog_feasibility_v2"
V1_PATH = "data/reference/validation/backlog_feasibility_v1.json"
V1_SHA256 = "363e352c447fead8149136eca79fcff2cba5f3890fd4e1f9c1d7ec645ee6bc32"
ENV_PREFIXES = (
    "MAPBIOMAS", "SITS", "AWS_ACCESS_KEY", "AWS_SECRET", "AWS_SESSION",
)
CONFIG_CANDIDATES = (
    "~/.sits", "~/.config/sits", "~/.mapbiomas", "~/.mapbiomas.json",
)
EMBEDDING_MODULES = ("torch", "transformers", "sentence_transformers")


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _default_which(name: str) -> str | None:
    return shutil.which(name)


def _default_rscript(args: list[str], *, timeout: int = 30) -> dict[str, Any]:
    completed = subprocess.run(
        ["Rscript", *args], capture_output=True, text=True, timeout=timeout,
    )
    return {
        "returncode": int(completed.returncode),
        "stdout": (completed.stdout or "").strip()[:400],
        "stderr": (completed.stderr or "").strip()[:400],
    }


def probe_environment(
    *,
    which: Callable[[str], str | None] = _default_which,
    rscript_runner: Callable[[list[str]], dict[str, Any]] = _default_rscript,
    spec_finder: Callable[[str], Any] = importlib.util.find_spec,
    env: dict[str, str] | None = None,
    config_paths: list[str] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    env_map = dict(os.environ if env is None else env)
    checks: dict[str, Any] = {}
    commands_used: list[str] = []

    r_path = which("R")
    checks["R"] = {
        "status": "available" if r_path else "absent",
        "path": r_path,
        "evidence_commands": ["shutil.which('R')"] if r_path else [],
    }
    if r_path:
        commands_used.append("shutil.which('R')")

    rscript_path = which("Rscript")
    checks["Rscript"] = {
        "status": "available" if rscript_path else "absent",
        "path": rscript_path,
        "evidence_commands": ["shutil.which('Rscript')"] if rscript_path else [],
    }
    if rscript_path:
        commands_used.append("shutil.which('Rscript')")

    if rscript_path:
        cmd = ["-e", "cat(requireNamespace('sits', quietly=TRUE))"]
        command_text = "Rscript -e \"cat(requireNamespace('sits', quietly=TRUE))\""
        commands_used.append(command_text)
        try:
            result = rscript_runner(cmd)
            stdout = str(result.get("stdout") or "").strip().upper()
            ok = result.get("returncode") == 0 and stdout.endswith("TRUE")
            absent = stdout.endswith("FALSE")
            checks["sits_package"] = {
                "status": "available" if ok else ("absent" if absent else "unknown"),
                "evidence_commands": [command_text],
                "returncode": result.get("returncode"),
                "stdout": result.get("stdout"),
                "stderr": result.get("stderr"),
            }
        except Exception as exc:  # noqa: BLE001
            checks["sits_package"] = {
                "status": "unknown",
                "evidence_commands": [command_text],
                "error": f"{type(exc).__name__}: {exc}",
            }
    else:
        checks["sits_package"] = {
            "status": "unknown",
            "evidence_commands": [],
            "reason": "Rscript ausente; impossivel consultar requireNamespace "
                      "sem inventar",
        }

    env_keys = sorted(
        key for key in env_map
        if key.upper().startswith(ENV_PREFIXES)
    )
    configs = list(config_paths if config_paths is not None else CONFIG_CANDIDATES)
    existing_configs = []
    for raw in configs:
        path = Path(os.path.expanduser(raw)) if isinstance(raw, str) else Path(raw)
        if path.exists():
            existing_configs.append(str(path))
    credential_present = bool(env_keys or existing_configs)
    checks["cube_credentials_config"] = {
        "status": "unknown" if credential_present else "absent",
        "env_key_names_present": env_keys,
        "config_paths_existing": existing_configs,
        "values_read": False,
        "evidence_commands": [
            "env key-name presence check (valores nunca lidos)",
            "config path existence check (conteudo nao lido)",
        ],
        "reason": "presenca declarada nao valida acesso/licenca; sem rede/"
                  "conta nao se comprova acesso" if credential_present
                  else "nenhuma credencial/config de cubos declarada no "
                       "ambiente/config legivel",
    }
    checks["cubes_accessible_without_account"] = {
        "status": "unknown",
        "evidence_commands": [],
        "reason": "acesso a cubos sem conta nao e testavel offline/sem rede; "
                  "nunca ok por padrao",
    }
    for module in EMBEDDING_MODULES:
        try:
            present = spec_finder(module) is not None
        except Exception:  # noqa: BLE001
            present = False
        command = f"importlib.util.find_spec({module!r}) is not None"
        checks[f"embedding_{module}"] = {
            "status": "available" if present else "absent",
            "evidence_commands": [command],
            "module": module,
        }
        commands_used.append(command)
    return checks, sorted(set(commands_used))


def _status(checks: dict[str, Any], key: str) -> str:
    return str((checks.get(key) or {}).get("status") or "unknown")


def build_backlog_feasibility_v2(
    root: str | Path = ".", *, date: str = "2026-12-18",
    probe: dict[str, Any] | None = None,
) -> dict[str, Any]:
    root_p = Path(root)
    v1_path = root_p / V1_PATH
    v1_sha = _sha256(v1_path)
    if v1_sha != V1_SHA256:
        raise ValueError(
            f"backlog_feasibility_v1.json divergente: {v1_sha} != {V1_SHA256}"
        )
    v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    if probe is None:
        checks, commands = probe_environment()
    else:
        checks = dict(probe.get("checks") or {})
        commands = list(probe.get("commands") or [])
    r18_reasons = []
    if _status(checks, "sits_package") != "available":
        r18_reasons.append(
            f"sits_package={_status(checks, 'sits_package')} (Rscript="
            f"{_status(checks, 'Rscript')})"
        )
    if _status(checks, "cubes_accessible_without_account") != "available":
        r18_reasons.append(
            "cubes_accessible_without_account="
            f"{_status(checks, 'cubes_accessible_without_account')}"
        )
    r18_reasons.append("R-06/G2 (M2) e decisao do dono nao satisfeitos")
    r19_reasons = []
    for module in EMBEDDING_MODULES:
        if _status(checks, f"embedding_{module}") != "available":
            r19_reasons.append(
                f"embedding_{module}={_status(checks, f'embedding_{module}')}"
            )
    r19_reasons.append("particoes externas unknown; R-06/G2 (M2) e decisao "
                       "do dono nao satisfeitos")
    items = {
        "R-18": {
            "name": "SITS/series temporais e fenologia",
            "status": "blocked",
            "owner": "ciencia/dados + engenharia",
            "reasons": r18_reasons,
            "dependencies_met": False,
            "pilot_allowed": False,
            "pilot_executed": False,
            "evidence_refs": ["Rscript", "sits_package",
                              "cube_credentials_config",
                              "cubes_accessible_without_account"],
        },
        "R-19": {
            "name": "embeddings/modelos profundos e active learning",
            "status": "blocked",
            "owner": "ciencia/modelagem",
            "reasons": r19_reasons,
            "dependencies_met": False,
            "pilot_allowed": False,
            "pilot_executed": False,
            "evidence_refs": [f"embedding_{m}" for m in EMBEDDING_MODULES],
        },
    }
    open_v3_decision = {
        "created": False,
        "checked_items": [{
            "id": "R-18", "class_before": "external",
            "class_after": "external", "changed": False,
        }, {
            "id": "R-19", "class_before": "external",
            "class_after": "external", "changed": False,
        }],
        "reason": "viabilidade local nao mudou a classe: R-18/R-19 continuam "
                  "bloqueados (sits/embeddings/cubos ausentes/unknown, M2 e "
                  "decisao do dono pendentes); open_decisions_v3 nao e criado",
    }
    report = {
        "schema_version": BACKLOG_V2_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T77 (Passo 58)",
        "status": "blocked",
        "mode": "offline_read_only_feasibility_probe",
        "source_v1": {
            "path": V1_PATH, "sha256": v1_sha,
            "bytes": int(v1_path.stat().st_size),
            "n_items": len(v1.get("items") or {}),
        },
        "environment_probe": {
            "checked_offline_only": True,
            "network_not_used": True,
            "download_not_executed": True,
            "values_secret_never_read": True,
            "credentials_only_presence_checked": True,
            "checks": checks,
            "commands_used": commands,
        },
        "items": items,
        "class_updates": open_v3_decision["checked_items"],
        "open_decisions_v3": open_v3_decision,
        "summary": {
            "n_items": len(items),
            "by_status": {"blocked": len(items)},
            "any_ok_claimed": False,
            "any_pilot_allowed": False,
            "pilot_executed": False,
            "class_changes_count": 0,
            "open_decisions_v3_created": False,
        },
        "no_network_used": True,
        "no_download_executed": True,
        "no_training_executed": True,
        "registry_changed": False,
        "note": "D-T77: probe local offline; R-18/R-19 permanecem blocked; "
                "nenhum piloto/download/treino; classes externas nao mudaram; "
                "open_decisions_v2 permanece (v3 nao criado); G2 blocked; "
                "0 champion.",
    }
    issues = validate_backlog_feasibility_v2(report, root_p)
    if issues:
        raise ValueError("backlog_feasibility_v2 invalido: " + "; ".join(issues))
    return report


def validate_backlog_feasibility_v2(
    report: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if report.get("schema_version") != BACKLOG_V2_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {report.get('schema_version')!r}")
    for flag in ("no_network_used", "no_download_executed",
                 "no_training_executed"):
        if report.get(flag) is not True:
            issues.append(f"{flag} deve ser true")
    if report.get("registry_changed") is not False:
        issues.append("registry_changed deve ser false")
    allowed = {"available", "absent", "unknown"}
    checks = dict((report.get("environment_probe") or {}).get("checks") or {})
    for name, info in checks.items():
        status = str((info or {}).get("status") or "")
        if status not in allowed:
            issues.append(f"status invalido em check {name}: {status!r}")
        if status == "available":
            commands = list((info or {}).get("evidence_commands") or [])
            if not commands or not all(str(c).strip() for c in commands):
                issues.append(
                    f"check available sem comando de evidencia: {name}"
                )
    items = dict(report.get("items") or {})
    for item_id in ("R-18", "R-19"):
        info = items.get(item_id)
        if not isinstance(info, dict):
            issues.append(f"item ausente: {item_id}")
            continue
        if info.get("status") != "blocked":
            issues.append(f"{item_id} deve permanecer blocked")
        if info.get("pilot_allowed") is not False or info.get(
            "pilot_executed"
        ) is not False:
            issues.append(f"{item_id} nao pode permitir/executar piloto")
        if info.get("dependencies_met") is not False:
            issues.append(f"{item_id} dependencies_met deve ser false")
    summary = dict(report.get("summary") or {})
    if summary.get("any_ok_claimed") is not False:
        issues.append("any_ok_claimed deve ser false")
    if summary.get("pilot_executed") is not False:
        issues.append("pilot_executed deve ser false")
    if summary.get("open_decisions_v3_created") is False:
        v3_path = root_p / "data/reference/validation/open_decisions_v3.json"
        if v3_path.exists():
            issues.append("open_decisions_v3 existe mas report declara nao criado")
    else:
        for item in report.get("class_updates") or []:
            if item.get("changed") is True and not item.get("evidence_sha256"):
                issues.append("mudanca de classe sem evidence_sha256")
    if report.get("class_updates"):
        for item in report["class_updates"]:
            if item.get("changed") is True and not item.get("evidence_sha256"):
                issues.append("class update sem evidence_sha256")
    return issues


__all__ = [
    "BACKLOG_V2_SCHEMA_VERSION",
    "EMBEDDING_MODULES",
    "ENV_PREFIXES",
    "V1_PATH",
    "V1_SHA256",
    "build_backlog_feasibility_v2",
    "probe_environment",
    "validate_backlog_feasibility_v2",
]
