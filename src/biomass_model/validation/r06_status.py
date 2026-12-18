"""Rotina de status R-06 (D-T53, Passo 30).

Consolida ledger v2, ultimo retry read-only, pacotes de contato, runner G2 e
dossie R-13/R-09 em ``r06_status_v1.json``. Mudancas so geram nova versao
quando ha mudanca real de estado (ou refresh pedido pelo dono); mesma entrada
retorna ``no_change_no_new_status``. Nunca afirma dado adquirido sem hash de
bruto e nunca fecha G2 sem dado real.
"""

from __future__ import annotations

from typing import Any

R06_STATUS_SCHEMA_VERSION = "r06_status_v1"


def _state_snapshot(
    ledger_v2: dict[str, Any],
    retry: dict[str, Any],
    packets: dict[str, Any],
    runner: dict[str, Any],
    dossier: dict[str, Any],
    source_hashes: dict[str, Any],
) -> dict[str, Any]:
    def _sha(key: str) -> str | None:
        info = source_hashes.get(key)
        if isinstance(info, dict):
            return info.get("sha256")
        return None

    return {
        "ledger_sha256": _sha("ledger_v2"),
        "ledger_schema_version": ledger_v2.get("schema_version"),
        "n_blocks": int(len(ledger_v2.get("blocks") or [])),
        "retry_sha256": _sha("retry"),
        "retry_date": retry.get("date"),
        "new_coordinates_or_eligible_data": bool(
            retry.get("new_coordinates_or_eligible_data")
        ),
        "packets_sha256": _sha("packets"),
        "packets_schema_version": packets.get("schema_version"),
        "n_packets": int(packets.get("n_packets") or 0),
        "data_acquired_claimed": bool(packets.get("data_acquired_claimed")),
        "runner_sha256": _sha("runner"),
        "runner_status": runner.get("status"),
        "g2_closed": bool(runner.get("g2_closed")),
        "n_eligible": int(runner.get("n_eligible") or 0),
        "dossier_sha256": _sha("dossier"),
        "dossier_status": dossier.get("status"),
        "dossier_ready_for_signoff": bool(dossier.get("ready_for_signoff")),
    }


def _milestones(
    state: dict[str, Any],
    retry: dict[str, Any],
    ledger_v2: dict[str, Any],
) -> dict[str, Any]:
    new_data = bool(state["new_coordinates_or_eligible_data"])
    g2_closed = bool(state["g2_closed"])
    dossier_ready = bool(state["dossier_ready_for_signoff"])
    m4_status = (
        "pending_owner_decision" if (g2_closed and dossier_ready) else "not_started"
    )
    deadlines: dict[str, list[str]] = {}
    for block in ledger_v2.get("blocks") or []:
        deadline = str(block.get("deadline") or "sem_prazo")
        deadlines.setdefault(deadline, []).append(str(block.get("source_id")))
    for key in deadlines:
        deadlines[key] = sorted(deadlines[key])
    return {
        "M1": {
            "name": "coords/fonte reais pos-2017",
            "owner": "ciencia/dados",
            "deadline": "2027-01-31 / 2027-02-10 (por fonte no ledger)",
            "status": "data_arrived_pending_intake" if new_data else "blocked",
            "criteria": ">=30 parcelas independentes/bioma/estrato, coords <=30 m "
                        "ou 4-6 casas, area >=0.25 ha, H/WD, periodo, sem I08",
            "blocker": None if new_data else "sem coordenadas/dados reais pos-2017",
            "next_step": "Passo 31 (tools/r06_intake.py sem dry-run; "
                         "real_data_confirmed=true somente com dados reais)",
        },
        "M2": {
            "name": "G2 final closed",
            "owner": "ciencia/modelagem",
            "deadline": "apos M1",
            "status": "closed" if g2_closed else "blocked",
            "criteria": "g2_acceptance_runner closed + real_data_confirmed=true + "
                        "temporal avaliado + >=30 elegiveis/bioma/estrato",
            "blocker": None if g2_closed else "G2 blocked/draft (n_eligible=0)",
        },
        "M3": {
            "name": "aceite R-13/R-09 (protocolo D-T34)",
            "owner": "ciencia/modelagem",
            "deadline": "apos M2",
            "status": "ready_for_signoff" if dossier_ready else "blocked",
            "criteria": "dossie ready_for_signoff com R-09 IC90 85-95% e R-13 "
                        "Sigma densidade*area/componentes D-T10/n>=30/sem I08",
            "blocker": None if dossier_ready else "dossie blocked_without_real_data",
        },
        "M4": {
            "name": "decisao do dono d_t7_acceptance_v1",
            "owner": "dono do produto + ciencia",
            "deadline": "apos M1-M3",
            "status": m4_status,
            "criteria": "d_t7_acceptance_v1 assinado com escopo/defeitos/prazo",
            "blocker": None if m4_status == "pending_owner_decision"
                       else "M1-M3 pendentes; nenhum aceite assinado",
        },
        "M5": {
            "name": "retreino *_v2/challengers (se aprovado)",
            "owner": "engenharia + ciencia",
            "deadline": "apos M4",
            "status": "not_started",
            "criteria": "novos challengers versionados, 30 CSVs congelados "
                        "preservados; promocao exige G2 final + gate R-02",
            "blocker": "M4 pendente; retreino adiado",
        },
        "deadlines_by_date": deadlines,
    }


def build_r06_status_report(
    *,
    ledger_v2: dict[str, Any],
    retry: dict[str, Any],
    packets: dict[str, Any],
    runner: dict[str, Any],
    dossier: dict[str, Any],
    source_hashes: dict[str, Any],
    date: str = "2026-12-18",
    previous_status: dict[str, Any] | None = None,
    owner_requested: bool = False,
) -> dict[str, Any]:
    """Consolida o status R-06 e decide se uma nova versao deve ser gerada."""
    state = _state_snapshot(
        ledger_v2, retry, packets, runner, dossier, source_hashes
    )
    if state["data_acquired_claimed"] and not any(
        str(k).startswith("raw") for k in source_hashes
    ):
        raise ValueError(
            "dado adquirido afirmado sem hash de bruto em source_hashes"
        )
    if previous_status is None:
        change_detected = None
        should_write = True
        action = "initial_status"
    else:
        prev_state = previous_status.get("state_snapshot")
        change_detected = prev_state != state
        if change_detected:
            should_write = True
            action = "update_status_new_version"
        elif owner_requested:
            should_write = True
            action = "owner_requested_refresh"
        else:
            should_write = False
            action = "no_change_no_new_status"

    new_data = bool(state["new_coordinates_or_eligible_data"])
    g2_closed = bool(state["g2_closed"])
    if g2_closed:
        overall = "g2_closed_pending_acceptance"
    elif new_data:
        overall = "data_arrived_pending_intake_and_g2"
    else:
        overall = "blocked_waiting_real_data"
    milestones = _milestones(state, retry, ledger_v2)
    report = {
        "schema_version": R06_STATUS_SCHEMA_VERSION,
        "date": date,
        "ticket": "R-06/D-T53 (Passo 30)",
        "status": overall,
        "g2_closed": g2_closed,
        "data_acquired_claimed": bool(state["data_acquired_claimed"]),
        "inputs": dict(source_hashes),
        "state_snapshot": state,
        "change_detection": {
            "previous_status_provided": previous_status is not None,
            "change_detected": change_detected,
            "owner_requested": bool(owner_requested),
            "should_write_new_version": bool(should_write),
            "status_action": action,
            "note": "nova versao somente com mudanca real de estado ou refresh "
                    "solicitado pelo dono; mesma entrada -> no_change_no_new_status",
        },
        "ledger": {
            "path": (source_hashes.get("ledger_v2") or {}).get("path"),
            "sha256": state["ledger_sha256"],
            "schema_version": state["ledger_schema_version"],
            "n_blocks": state["n_blocks"],
        },
        "last_retry": {
            "path": (source_hashes.get("retry") or {}).get("path"),
            "sha256": state["retry_sha256"],
            "date": retry.get("date"),
            "new_coordinates_or_eligible_data": bool(
                retry.get("new_coordinates_or_eligible_data")
            ),
            "note": "retry sem mudanca; nenhum ledger novo" if not new_data else
                    "dados novos detectados: seguir ao Passo 31",
        },
        "contact_packets": {
            "path": (source_hashes.get("packets") or {}).get("path"),
            "sha256": state["packets_sha256"],
            "schema_version": state["packets_schema_version"],
            "n_packets": state["n_packets"],
            "data_acquired_claimed": bool(state["data_acquired_claimed"]),
            "follow_up_default": "not_sent (sent_at/response_at/response_hash null)",
        },
        "g2_runner": {
            "path": (source_hashes.get("runner") or {}).get("path"),
            "sha256": state["runner_sha256"],
            "status": state["runner_status"],
            "g2_closed": g2_closed,
            "n_eligible": state["n_eligible"],
            "failures": list(runner.get("failures") or []),
        },
        "dossier": {
            "path": (source_hashes.get("dossier") or {}).get("path"),
            "sha256": state["dossier_sha256"],
            "status": state["dossier_status"],
            "ready_for_signoff": state["dossier_ready_for_signoff"],
        },
        "milestones": milestones,
        "next_trigger": "data nova com new_coordinates_or_eligible_data=true "
                        "-> Passo 31 (intake real/LOSO/G2); nao seguir aos "
                        "demais passos; nenhum g2_closed=true sem dado real",
        "note": "Status R-06 read-only D-T53: consolida ledger v2, retry, "
                "pacotes, runner e dossie por hash; nenhum dado adquirido "
                "afirmado sem hash; nenhum G2 fechado sem dado real.",
    }
    return report


__all__ = ["R06_STATUS_SCHEMA_VERSION", "build_r06_status_report"]
