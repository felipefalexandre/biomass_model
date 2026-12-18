"""Viabilidade read-only do backlog R-18/R-19/R-10 (D-T54, Passo 32).

Nao baixa cubos, nao treina, nao registra modelo. Faz apenas checagens
offline de ambiente/pacotes e devolve status por item (blocked/unknown;
nunca ``ok`` por padrao) + plano de piloto com gates de paridade, sem
vazamento temporal, baseline pareado e decisao registrada antes de qualquer
execucao.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
from typing import Any

FEASIBILITY_SCHEMA_VERSION = "backlog_feasibility_v1"
PILOT_GATES = [
    "paridade amostra x cubo (mesma timeline/resolucao/CRS)",
    "sem vazamento temporal (janela anual so com dados ate o ano de referencia)",
    "baseline pareado (mesmo split/seed/features/baseline)",
    "decisao registrada em docs/135 antes de qualquer execucao",
    "avaliacao em blocos espaciais/validacao externa antes de promover",
]


def probe_environment_readonly() -> dict[str, Any]:
    """Checagens offline: pacotes/executaveis; nada de rede/credenciais."""
    def _spec(name: str) -> bool:
        try:
            return bool(importlib.util.find_spec(name) is not None)
        except (ImportError, ValueError):
            return False

    sits_python = _spec("sits") or _spec("pysits")
    rscript_path = shutil.which("Rscript")
    r_sits = False
    if rscript_path:
        try:
            completed = subprocess.run(
                [rscript_path, "--vanilla", "-e",
                 "cat(as.integer(requireNamespace('sits', quietly=TRUE)))"],
                capture_output=True, text=True, timeout=15,
            )
            r_sits = bool(
                completed.returncode == 0 and completed.stdout.strip() == "1"
            )
        except Exception:  # noqa: BLE001
            r_sits = False
    return {
        "checked_offline_only": True,
        "network_not_used": True,
        "credentials_not_read": True,
        "sits_python_available": bool(sits_python),
        "rscript_available": bool(rscript_path),
        "r_sits_available": bool(r_sits),
        "torch_available": bool(_spec("torch")),
        "tensorflow_available": bool(_spec("tensorflow")),
        "sklearn_available": bool(_spec("sklearn")),
        "cubes_accessible_without_account": "unknown",
        "embedding_packages_available": bool(
            _spec("torch") or _spec("tensorflow")
        ),
    }


def _tri(value: Any) -> str:
    if value is True:
        return "available"
    if value is False:
        return "absent"
    return "unknown"


def assess_backlog_feasibility(
    *,
    probe: dict[str, Any] | None = None,
    g2_closed: bool = False,
    owner_decision_registered: bool = False,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    env = dict(probe) if probe is not None else probe_environment_readonly()
    dependencies_met = bool(g2_closed and owner_decision_registered)
    sits_available = bool(
        env.get("sits_python_available") or env.get("r_sits_available")
    )
    cubes = env.get("cubes_accessible_without_account", "unknown")
    emb_available = env.get("embedding_packages_available")
    if emb_available is None:
        emb_available = bool(
            env.get("torch_available") or env.get("tensorflow_available")
        )
    if sits_available:
        sits_viability = "available"
    elif (
        env.get("sits_python_available") is False
        and env.get("r_sits_available") is False
    ):
        sits_viability = "absent"
    else:
        sits_viability = "unknown"

    r18_viability = {
        "sits_runtime": sits_viability,
        "cubes_accessible_without_account": cubes if cubes in {
            "available", "absent", "unknown"
        } else "unknown",
        "offline_only": bool(env.get("checked_offline_only", False)),
    }
    r18_viable = (
        r18_viability["sits_runtime"] == "available"
        and r18_viability["cubes_accessible_without_account"] == "available"
    )
    r18_status = (
        "viable_pending_owner_go"
        if (dependencies_met and r18_viable)
        else "blocked"
    )

    r19_viability = {
        "torch": _tri(env.get("torch_available")),
        "tensorflow": _tri(env.get("tensorflow_available")),
        "sklearn": _tri(env.get("sklearn_available")),
        "embedding_packages": _tri(emb_available),
        "external_partitions": "unknown",
    }
    r19_viable = (
        r19_viability["embedding_packages"] == "available"
        and r19_viability["external_partitions"] == "available"
    )
    r19_status = (
        "viable_pending_owner_go"
        if (dependencies_met and r19_viable)
        else "blocked"
    )

    r10_status = (
        "viable_pending_owner_go"
        if (dependencies_met and env.get("herbaceous_source_documented") is True)
        else "blocked_external_decision"
    )

    items = {
        "R-18": {
            "name": "SITS/series temporais e fenologia",
            "status": r18_status,
            "viability": r18_viability,
            "dependencies": [
                {"dependency": "R-06/G2 (M2)", "satisfied": bool(g2_closed)},
                {"dependency": "decisao do dono", "satisfied": bool(owner_decision_registered)},
            ],
            "dependencies_met": dependencies_met,
            "owner": "ciencia/dados + engenharia",
            "pilot_allowed": False,
            "reason": "exploratorio; sem SITS/cubos verificados sem conta e "
                      "sem M2/decisao do dono; nao executar nesta rodada",
        },
        "R-19": {
            "name": "embeddings/modelos profundos e active learning",
            "status": r19_status,
            "viability": r19_viability,
            "dependencies": [
                {"dependency": "R-06/G2 (M2)", "satisfied": bool(g2_closed)},
                {"dependency": "decisao do dono", "satisfied": bool(owner_decision_registered)},
                {"dependency": "particoes externas", "satisfied": False},
            ],
            "dependencies_met": dependencies_met,
            "owner": "ciencia/modelagem",
            "pilot_allowed": False,
            "reason": "exploratorio; depende de M2/particoes externas/decisao; "
                      "active learning so para priorizar rotulos reais",
        },
        "R-10": {
            "name": "componente nao lenhoso",
            "status": r10_status,
            "viability": {
                "external_herbaceous_source": _tri(
                    env.get("herbaceous_source_documented")
                ),
            },
            "dependencies": [
                {"dependency": "fonte externa de herbaceo", "satisfied": False},
                {"dependency": "decisao do dono", "satisfied": bool(owner_decision_registered)},
            ],
            "dependencies_met": dependencies_met,
            "owner": "dono do produto + ciencia/dados",
            "pilot_allowed": False,
            "reason": "fonte externa + decisao; defaults nao lenhosos nao "
                      "calibrados localmente; nao executar",
        },
    }
    return {
        "schema_version": FEASIBILITY_SCHEMA_VERSION,
        "date": date,
        "ticket": "Backlog/D-T54 (Passo 32)",
        "status": "blocked",
        "environment_probe": env,
        "dependencies": {
            "g2_closed": bool(g2_closed),
            "owner_decision_registered": bool(owner_decision_registered),
            "met": dependencies_met,
        },
        "items": items,
        "summary": {
            "n_items": len(items),
            "by_status": {
                status: int(sum(
                    1 for it in items.values() if it["status"] == status
                ))
                for status in sorted({it["status"] for it in items.values()})
            },
            "n_blocked_or_pending": int(sum(
                1 for it in items.values() if it["status"] != "ok"
            )),
            "any_ok_claimed": any(it["status"] == "ok" for it in items.values()),
            "any_pilot_allowed": any(it["pilot_allowed"] for it in items.values()),
        },
        "pilot_plan": {
            "executed": False,
            "gates": list(PILOT_GATES),
            "items": {
                key: {
                    "pilot_allowed": False,
                    "status": item["status"],
                    "planned_gates": list(PILOT_GATES),
                    "note": "nenhum cubo baixado, nenhum treino, nenhum "
                            "registro no registry; executar somente apos "
                            "gates e decisao registrada",
                }
                for key, item in items.items()
            },
        },
        "no_external_data_downloaded": True,
        "no_training_executed": True,
        "registry_changed": False,
        "note": "Feasibility read-only D-T54: viabilidade ausente e unknown, "
                "itens bloqueados permanecem blocked, nunca ok por padrao; "
                "somente preparacao de plano de piloto.",
    }


__all__ = [
    "FEASIBILITY_SCHEMA_VERSION",
    "PILOT_GATES",
    "assess_backlog_feasibility",
    "probe_environment_readonly",
]
