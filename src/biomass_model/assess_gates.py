"""Assessores por portão G0/G1/G3/G4/G5/G7 (D-T51/D-T52, Passo 29).

Espelho de ``g6_assessment_v1``: cada portão tem status em
{fechado, fechado_com_excecoes, parcial, blocked}, blockers com dono,
exceptions com owner+ticket, evidence com hashes e fail-closed: status
fechado com blocker e rebaixado para parcial; blocker sem dono, exception
sem owner/ticket ou status invalido falham (ValueError). Nenhum portão e
declarado completo para MRV e nada e assinado/promovido.
"""

from __future__ import annotations

from typing import Any

GATE_ASSESSMENT_SCHEMA_VERSION = "gate_assessment_v1"
VALID_GATES = ("G0", "G1", "G3", "G4", "G5", "G7")
VALID_STATUSES = ("fechado", "fechado_com_excecoes", "parcial", "blocked")
_HEX = set("0123456789abcdef")


def _is_sha64(value: Any) -> bool:
    text = str(value or "").strip().lower()
    return len(text) == 64 and all(ch in _HEX for ch in text)


def build_gate_assessment(
    gate: str,
    requested_status: str,
    *,
    blockers: list[dict[str, Any]] | None = None,
    exceptions: list[dict[str, Any]] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    checks: dict[str, Any] | None = None,
    revert_rule: str | None = None,
    notes: list[str] | None = None,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    if gate not in VALID_GATES:
        raise ValueError(f"gate invalido: {gate!r}")
    if requested_status not in VALID_STATUSES:
        raise ValueError(f"status invalido: {requested_status!r}")
    blockers_list = list(blockers or [])
    for blocker in blockers_list:
        if (
            not isinstance(blocker, dict)
            or not str(blocker.get("blocker") or "").strip()
            or not str(blocker.get("owner") or "").strip()
        ):
            raise ValueError(
                "blocker sem dono ou invalido: exige {'blocker','owner'}"
            )
    exceptions_list = list(exceptions or [])
    for exc in exceptions_list:
        if (
            not isinstance(exc, dict)
            or not str(exc.get("ticket") or "").strip()
            or not str(exc.get("owner") or "").strip()
        ):
            raise ValueError(
                "exception sem owner/ticket: exige {'ticket','owner'}"
            )
    evidence_list = list(evidence or [])
    for ev in evidence_list:
        if not isinstance(ev, dict) or not str(ev.get("ref") or "").strip():
            raise ValueError("evidence sem ref")
        if ev.get("sha256") is not None and not _is_sha64(ev.get("sha256")):
            raise ValueError(f"evidence sha256 invalido em {ev.get('ref')!r}")
    status = requested_status
    reverted = False
    if requested_status in {"fechado", "fechado_com_excecoes"} and blockers_list:
        status = "parcial"
        reverted = True
    checks_out = {str(k): bool(v) for k, v in (checks or {}).items()}
    checks_out.setdefault("no_blockers", len(blockers_list) == 0)
    checks_out.setdefault("exceptions_owned", all(
        bool(e.get("ticket")) and bool(e.get("owner")) for e in exceptions_list
    ))
    checks_out.setdefault("evidence_present", len(evidence_list) > 0)
    return {
        "schema_version": GATE_ASSESSMENT_SCHEMA_VERSION,
        "date": date,
        "ticket": "Passo 29/D-T51",
        "gate": gate,
        "requested_status": requested_status,
        "status": status,
        "reverted_to_parcial_due_to_blockers": bool(reverted),
        "blockers": blockers_list,
        "exceptions": exceptions_list,
        "evidence": evidence_list,
        "checks": checks_out,
        "revert_rule": revert_rule or (
            "fail-closed: novo fail/anomalia nao classificada/sem dono ou "
            "lock drift/record_hash instavel reabre para parcial; status "
            "fechado com blocker e rebaixado a parcial"
        ),
        "notes": list(notes or []),
        "note": "Assessment de portao D-T51; nao declara MRV completo, nao "
                "assina aceite e nao promove modelo.",
    }


def _bool_checks_blockers(
    checks: dict[str, bool],
    messages: dict[str, str],
    owners: dict[str, str],
    default_owner: str,
) -> list[dict[str, str]]:
    return [
        {"blocker": messages.get(name, f"check falhou: {name}"),
         "owner": owners.get(name, default_owner)}
        for name, ok in checks.items() if not ok
    ]


def assess_g0(
    model_cards: list[dict[str, Any]],
    *, evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cards = list(model_cards or [])
    checks = {
        "cards_ge_3": len(cards) >= 3,
        "all_experimental": bool(cards) and all(
            bool(c.get("experimental")) for c in cards
        ),
        "none_champion": bool(cards) and all(
            not bool(c.get("champion")) for c in cards
        ),
        "none_mrv_ready": bool(cards) and all(
            not bool(c.get("mrv_ready")) for c in cards
        ),
        "all_changelog": bool(cards) and all(
            int(c.get("changelog_entries") or 0) > 0 for c in cards
        ),
        "all_limitations": bool(cards) and all(
            int(c.get("limitations_count") or 0) > 0 for c in cards
        ),
    }
    blockers = [{
        "blocker": "G0 cobre status experimental; liberacao MRV exige G2/G3/G4 "
                   "completos e model cards de novas versoes",
        "owner": "dono do produto + ciencia",
    }]
    blockers += _bool_checks_blockers(
        checks,
        {k: f"g0_check_falhou:{k}" for k in checks},
        {}, "QA + ciencia",
    )
    return build_gate_assessment(
        "G0", "parcial", blockers=blockers, evidence=evidence, checks=checks,
        notes=["cards experimentais, nao MRV completo (D-T51/D-T7)"],
    )


def assess_g1(
    export: dict[str, Any],
    plausibility: dict[str, Any],
    provenance: dict[str, Any],
    g6_status: str,
    g6_exceptions: list[dict[str, Any]],
    *, evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    exceptions = []
    for exc in g6_exceptions or []:
        exceptions.append({
            "ticket": exc.get("ticket"),
            "owner": exc.get("owner"),
            "flag": exc.get("flag"),
            "n": exc.get("n"),
            "table": exc.get("table"),
            "reason": "ready.csv legado lenhoso (tabela intocada)",
        })
    try:
        obs_max = float(plausibility.get("observed_max_mg_ha"))
    except (TypeError, ValueError):
        obs_max = float("inf")
    try:
        obs_min = float(plausibility.get("observed_min_mg_ha"))
    except (TypeError, ValueError):
        obs_min = float("-inf")
    max_allowed = float(plausibility.get("max_allowed_mg_ha", 500.0))
    min_allowed = float(plausibility.get("min_allowed_mg_ha", 0.1))
    checks = {
        "export_versioned": bool(
            int(export.get("rows") or 0) == 599
            and _is_sha64(export.get("sha256"))
            and export.get("manifest_exists") is True
        ),
        "metadata_real": bool(provenance.get("licenses_present") is True
                              and provenance.get("class_provenance") is True),
        "plausibility_no_flags": int(plausibility.get("n_flagged") or 0) == 0,
        "plausibility_bounds": bool(
            obs_max <= max_allowed and obs_min >= min_allowed
        ),
        "traceability": bool(
            provenance.get("tree_source_schema") == "tree_source_v1"
            and provenance.get("record_hash_stable") is True
        ),
        "g6_closed_with_exceptions": bool(
            g6_status == "fechado_com_excecoes_conhecidas"
        ),
        "legacy_exception_registered": len(exceptions) > 0,
    }
    blockers = _bool_checks_blockers(
        checks,
        {
            "export_versioned": "ready_r04_v3.csv/manifesto ausente ou divergente",
            "metadata_real": "metadados/licencas ausentes no export canonico",
            "plausibility_no_flags": "QA de plausibilidade com flags abertos",
            "plausibility_bounds": "valor observado fora de [0.1, 500] Mg/ha",
            "traceability": "tree_source_v1 ou record_hash estavel ausente",
            "g6_closed_with_exceptions": "G6 nao fechado com excecoes legadas",
            "legacy_exception_registered": "excecao ready.csv legado sem ticket",
        },
        {}, "QA + ciencia/dados",
    )
    status = "fechado_com_excecoes" if not blockers else "parcial"
    return build_gate_assessment(
        "G1", status, blockers=blockers, exceptions=exceptions,
        evidence=evidence, checks=checks,
        notes=["D-T52: export canonico + metadados reais + QA de plausibilidade "
               "+ rastreabilidade; excecao unica = ready.csv legado lenhoso"],
    )


def assess_g3(
    conformal: dict[str, Any],
    *,
    d_t17_active: bool,
    dossier: dict[str, Any],
    evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    checks = {
        "conformal_present": bool(
            conformal.get("present") is True and int(conformal.get("n") or 0) > 0
        ),
        "d_t17_resolved": not bool(d_t17_active),
        "dossier_ready": bool(
            dossier.get("status") == "ready_for_signoff"
            and dossier.get("ready_for_signoff") is True
        ),
        "acceptance_metrics_complete": bool(
            (dossier.get("checks") or {}).get("acceptance_metrics_complete") is True
        ),
    }
    blockers = []
    if not checks["conformal_present"]:
        blockers.append({
            "blocker": "conformal/AOA ausente ou sem n",
            "owner": "ciencia/modelagem",
        })
    if not checks["d_t17_resolved"]:
        blockers.append({
            "blocker": "D-T17 ativo: IC90 Maraca 0.333 em biomassa alta sem "
                       "correcao validada em sitios independentes",
            "owner": "ciencia/modelagem",
        })
    if not checks["dossier_ready"] or not checks["acceptance_metrics_complete"]:
        blockers.append({
            "blocker": "aceite R-09/R-13 bloqueado (dossie blocked_without_real_data; "
                       "sem sitios independentes pos-2017)",
            "owner": "ciencia/modelagem",
        })
    status = "fechado" if not blockers else "parcial"
    return build_gate_assessment(
        "G3", status, blockers=blockers, evidence=evidence, checks=checks,
        notes=["G3 parcial com D-T17 ativo; IC de produto nao pode ser "
               "apresentado como calibrado em biomassa alta"],
    )


def assess_g4(
    domain: dict[str, Any],
    support: dict[str, Any],
    ibge: dict[str, Any],
    aoa: dict[str, Any],
    *, evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    classes_without = int(support.get("classes_without_support") or 0)
    checks = {
        "domain_canonical": bool(
            int(domain.get("canonical_classes_count") or 0) == 24
            and domain.get("contract_version") == "reissue_v2"
            and domain.get("fail_closed") is True
        ),
        "support_policy": bool(
            support.get("policy") == "support_min_n_v1"
            and int(support.get("min_n") or 0) >= 3
            and support.get("unsupported_declared") is True
        ),
        "ibge_templates": bool(
            int(ibge.get("templates_covered") or 0) >= 2
            and ibge.get("fitofisionomia_source") == "ibge_raster"
        ),
        "aoa_calibrated": bool(
            aoa.get("calibrated_error_rates") is True
            and aoa.get("signal_only") is False
        ),
        "all_classes_supported": classes_without == 0,
    }
    blockers = []
    if not checks["domain_canonical"]:
        blockers.append({"blocker": "dominio canonico/reissue_v2 fail-closed ausente",
                         "owner": "QA + geoespacial"})
    if not checks["support_policy"]:
        blockers.append({"blocker": "politica support_min_n_v1/unsupported ausente",
                         "owner": "ciencia/modelagem"})
    if not checks["ibge_templates"]:
        blockers.append({"blocker": "cobertura IBGE < 2 templates ou source invalido",
                         "owner": "dono do produto + ciencia"})
    if not checks["aoa_calibrated"]:
        blockers.append({
            "blocker": "AOA apenas sinaliza (sem taxa de erro dentro/fora "
                       "calibrada); validacao independente pendente",
            "owner": "geoespacial + ciencia/modelagem",
        })
    if not checks["all_classes_supported"]:
        blockers.append({
            "blocker": f"{classes_without} classes de vegetacao sem suporte no "
                       "treino (declaradas sem_calculo; D-T11/D-T24)",
            "owner": "ciencia/modelagem",
        })
    status = "fechado" if not blockers else "parcial"
    return build_gate_assessment(
        "G4", status, blockers=blockers, evidence=evidence, checks=checks,
        notes=["dominio canonico reissue_v2; IBGE 2 templates; D-T48 nao "
               "expandir nesta janela; AOA nao calibrada"],
    )


def assess_g5(
    *,
    lock: dict[str, Any],
    lock_check: dict[str, Any],
    drill: dict[str, Any],
    tests: dict[str, Any],
    evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    joblib_exc = drill.get("joblib_blob_exception") or {}
    exceptions = []
    if joblib_exc:
        exceptions.append({
            "ticket": joblib_exc.get("ticket"),
            "owner": joblib_exc.get("owner"),
            "status": joblib_exc.get("status"),
            "reason": joblib_exc.get("reason"),
            "n_bundles": joblib_exc.get("n_bundles"),
            "n_byte_identical": joblib_exc.get("n_byte_identical"),
            "policy": joblib_exc.get("policy"),
        })
    checks = {
        "lock_valid": bool(
            _is_sha64(lock.get("sha256"))
            and lock.get("schema_version") == "environment_lock_v1"
        ),
        "lock_ok": bool(
            lock_check.get("status") == "ok"
            and int(lock_check.get("n_divergences") or 0) == 0
        ),
        "drill_v2_schema": drill.get("schema_version") == "reproducibility_drill_v2",
        "record_hash_stable": bool(
            (drill.get("record_hash_stability") or {}).get("stable") is True
        ),
        "fixed_targets_match": bool(
            drill.get("all_fixed_timestamp_deterministic_match") is True
        ),
        "contracts_match": bool(drill.get("all_contracts_match") is True),
        "report_matches_except_joblib": bool(
            drill.get("reissue_v2_report_matches_except_joblib_hashes") is True
        ),
        "joblib_exception_documented": bool(
            joblib_exc.get("status") == "not_byte_reproducible"
            and str(joblib_exc.get("owner") or "").strip()
            and str(joblib_exc.get("ticket") or "").strip()
        ),
        "tests_green": bool(
            int(tests.get("failed") or 0) == 0
            and int(tests.get("errors") or 0) == 0
            and int(tests.get("skipped") or 0) == 0
            and int(tests.get("passed") or 0) >= int(tests.get("min_required") or 379)
        ),
    }
    blockers = _bool_checks_blockers(
        checks,
        {
            "lock_valid": "environment_lock invalido/ausente",
            "lock_ok": "environment_lock drift: runtime diverge do lock",
            "drill_v2_schema": "reproducibility_drill_v2 ausente",
            "record_hash_stable": "record_hash instavel",
            "fixed_targets_match": "alvos deterministicos do drill divergentes",
            "contracts_match": "contratos reissue_v2 divergentes",
            "report_matches_except_joblib": "relatorio reissue_v2 difere alem de joblib",
            "joblib_exception_documented": "excecao .joblib nao documentada",
            "tests_green": "suite de testes nao verde/abaixo da baseline",
        },
        {}, "engenharia + QA",
    )
    if not exceptions:
        blockers.append({
            "blocker": "excecao .joblib nao registrada (ticket/owner)",
            "owner": "engenharia + QA",
        })
    status = "fechado_com_excecoes" if not blockers else "parcial"
    return build_gate_assessment(
        "G5", status, blockers=blockers, exceptions=exceptions,
        evidence=evidence, checks=checks,
        notes=["D-T50 opcao (a): hash logico/record_hash/lock autoritativos; "
               ".joblib nao byte-reprodutivel como excecao documentada"],
    )


def assess_g7(
    index: dict[str, Any],
    audit: dict[str, Any],
    model_cards: list[dict[str, Any]],
    *,
    g2_closed: bool = False,
    external_audit_done: bool = False,
    evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cards = list(model_cards or [])
    audit_checks = dict(audit.get("checks") or {})
    checks = {
        "index_valid": bool(
            _is_sha64(index.get("sha256"))
            and str(index.get("schema_version") or "").startswith(
                "g7_traceability_index_v"
            )
        ),
        "audit_ok": audit.get("status") == "ok",
        "audit_honest_partial": audit.get("g7_status") == "parcial",
        "audit_hashes_match": audit_checks.get("hashes_match") is True,
        "audit_no_unindexed": audit_checks.get("no_unindexed_json") is True,
        "cards_changelog": bool(cards) and all(
            int(c.get("changelog_entries") or 0) > 0 for c in cards
        ),
        "g2_closed_for_promotion": bool(g2_closed),
        "external_audit_done": bool(external_audit_done),
    }
    blockers = []
    if not checks["audit_ok"] or not checks["audit_hashes_match"] or not checks["index_valid"]:
        blockers.append({
            "blocker": "indice/auditoria G7 ausente/divergente",
            "owner": "QA + ciencia",
        })
    if not checks["audit_no_unindexed"]:
        blockers.append({
            "blocker": "artefatos JSON nao indexados na auditoria G7",
            "owner": "QA + ciencia",
        })
    if not checks["cards_changelog"]:
        blockers.append({
            "blocker": "model card sem changelog",
            "owner": "dono do produto + ciencia",
        })
    if not checks["g2_closed_for_promotion"]:
        blockers.append({
            "blocker": "G7 parcial: promocao/auditoria justificada so com G2 final "
                       "(G2 blocked)",
            "owner": "dono do produto + ciencia",
        })
    if not checks["external_audit_done"]:
        blockers.append({
            "blocker": "auditoria externa independente pendente",
            "owner": "dono do produto + ciencia",
        })
    status = "fechado" if not blockers else "parcial"
    return build_gate_assessment(
        "G7", status, blockers=blockers, evidence=evidence, checks=checks,
        notes=["D-T44: G7 permanece parcial; indice/auditoria v2 snapshot; "
               "indice v3 em preparacao no Passo 29.3"],
    )


def validate_status_transition(
    previous_status: str,
    current_status: str,
    *,
    previous_evidence: list[dict[str, Any]] | None = None,
    new_evidence: list[dict[str, Any]] | None = None,
    justification: str | None = None,
) -> bool:
    """Fail-closed: mudanca de status exige evidencia nova com sha256 e justificativa."""
    allowed = set(VALID_STATUSES) | {"fechado_com_excecoes_conhecidas"}
    if previous_status not in allowed:
        raise ValueError(f"status anterior invalido: {previous_status!r}")
    if current_status not in allowed:
        raise ValueError(f"status atual invalido: {current_status!r}")
    if previous_status == current_status:
        return True
    previous_refs = {
        str(ev.get("ref")) for ev in (previous_evidence or [])
        if isinstance(ev, dict) and ev.get("ref")
    }
    fresh = []
    for ev in (new_evidence or []):
        if not isinstance(ev, dict) or not str(ev.get("ref") or "").strip():
            continue
        if str(ev.get("ref")) in previous_refs:
            continue
        if _is_sha64(ev.get("sha256")):
            fresh.append(ev)
    if not fresh:
        raise ValueError(
            "mudanca de status exige evidencia nova com sha256: "
            f"{previous_status}->{current_status}"
        )
    if not str(justification or "").strip():
        raise ValueError(
            "mudanca de status exige justificativa: "
            f"{previous_status}->{current_status}"
        )
    return True


__all__ = [
    "GATE_ASSESSMENT_SCHEMA_VERSION",
    "VALID_GATES",
    "VALID_STATUSES",
    "build_gate_assessment",
    "assess_g0",
    "assess_g1",
    "assess_g3",
    "assess_g4",
    "assess_g5",
    "assess_g7",
    "validate_status_transition",
]
