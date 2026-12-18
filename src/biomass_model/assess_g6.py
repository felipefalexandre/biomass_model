"""Consolidacao do gate G6 (D-T46, Passo 23).

Combina os relatorios versionados do sweep de rasters, triagem de warns,
sweep de tabelas e diagnostico dos achados de ready.csv num unico artefato
``g6_assessment_v1.json``. A politica D-T46 ``fechado_com_excecoes_conhecidas``
so e concedida se TODOS os checks automatizados passarem e todas as excecoes
forem legadas, conhecidas, com dono/ticket e com destino em v2/v3; qualquer
fail, anomalia nao classificada/sem dono ou divergencia de agregacao mantem
``parcial`` (fail-closed). Nao altera nenhum dado historico.
"""

from __future__ import annotations

from typing import Any

G6_ASSESSMENT_SCHEMA_VERSION = "g6_assessment_v1"
POLICY_DECISION = "D-T46"
POLICY_SELECTED = "fechado_com_excecoes_conhecidas"


def build_g6_assessment(
    raster_sweep: dict[str, Any],
    raster_triage: dict[str, Any],
    table_sweep: dict[str, Any],
    ready_findings: dict[str, Any],
    *,
    source_hashes: dict[str, Any] | None = None,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    """Consolida G6 conforme D-T46 (fechado com excecoes legadas ou parcial)."""
    blockers: list[str] = []

    sweep_by_status = dict(raster_sweep.get("by_status") or {})
    sweep_fail = int(sweep_by_status.get("fail") or 0)
    if sweep_fail > 0:
        blockers.append("raster_sweep_fail_present")
    if int(raster_sweep.get("by_flag", {}).get("raster_sem_crs", 0) or 0) > 0:
        blockers.append("raster_sweep_crs_flag")

    triage_anomalies = int(raster_triage.get("n_anomalies") or 0)
    triage_items = list(raster_triage.get("items") or [])
    triage_unexpected = [
        item for item in triage_items
        if not bool(item.get("expected"))
    ]
    if triage_anomalies > 0 or triage_unexpected or (
        raster_triage.get("anomalies") or []
    ):
        blockers.append("raster_triage_anomalies_present")
    triage_checks = dict(raster_triage.get("by_check") or {})
    for check, counts in triage_checks.items():
        if int((counts or {}).get("anomaly") or 0) > 0:
            blockers.append(f"raster_triage_{check}_anomaly")

    table_by_status = dict(table_sweep.get("by_status") or {})
    if int(table_by_status.get("fail") or 0) > 0:
        blockers.append("table_sweep_fail_present")
    table_triage = dict(table_sweep.get("triage") or {})
    findings_list = list(table_triage.get("findings") or [])
    if table_triage.get("unexpected_findings"):
        blockers.append("table_sweep_unexpected_findings")
    if findings_list and not bool(table_triage.get("all_anomalies_owned", False)):
        blockers.append("table_sweep_anomalies_not_owned")

    # Every flagged table row/flag must be covered by an owned/ticketed finding.
    findings_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for finding in findings_list:
        table_key = str(finding.get("table") or finding.get("table_label") or "")
        flag = str(finding.get("flag"))
        findings_by_key[(table_key, flag)] = finding
        label = str(finding.get("table_label") or "")
        if label:
            findings_by_key[(label, flag)] = finding
    tt_by_flag: dict[str, int] = {}
    for item in table_sweep.get("items") or []:
        table_path = str(item.get("path") or "")
        table_label = str(item.get("label") or "")
        for flag, count in (item.get("by_flag") or {}).items():
            tt_by_flag[str(flag)] = tt_by_flag.get(str(flag), 0) + int(count)
            covered = (
                (table_path, str(flag)) in findings_by_key
                or (table_label, str(flag)) in findings_by_key
            )
            if int(count) > 0 and not covered:
                blockers.append(f"table_flag_without_finding:{table_path}:{flag}")
    for key, finding in findings_by_key.items():
        if not str(finding.get("owner") or "").strip():
            blockers.append(f"finding_without_owner:{key[0]}:{key[1]}")
        if not str(finding.get("ticket") or "").strip():
            blockers.append(f"finding_without_ticket:{key[0]}:{key[1]}")
        if not bool(finding.get("known_registered", False)):
            blockers.append(f"finding_not_known_registered:{key[0]}:{key[1]}")

    rf_summary = dict(ready_findings.get("summary") or {})
    if rf_summary.get("tables_unchanged") is not True:
        blockers.append("ready_tables_changed")
    if rf_summary.get("all_findings_excluded_with_reason_v3") is not True:
        blockers.append("legacy_findings_not_excluded_with_reason_v3")
    if int(rf_summary.get("v3_n_above_600") or 0) != 0:
        blockers.append("v3_has_values_above_600")
    if int(rf_summary.get("v3_n_outside_domain") or 0) != 0:
        blockers.append("v3_has_rows_outside_domain")
    rf_by_flag = {
        str(k): int(v) for k, v in (rf_summary.get("by_flag") or {}).items()
    }
    if rf_by_flag != {k: int(v) for k, v in tt_by_flag.items()}:
        blockers.append("ready_findings_vs_table_sweep_mismatch")
    if int(rf_summary.get("n_findings") or 0) != int(sum(rf_by_flag.values())):
        blockers.append("ready_findings_count_mismatch")

    exceptions: list[dict[str, Any]] = []
    for finding in findings_list:
        exceptions.append({
            "ticket": finding.get("ticket"),
            "flag": finding.get("flag"),
            "table": finding.get("table"),
            "table_label": finding.get("table_label"),
            "n": int(finding.get("n") or 0),
            "owner": finding.get("owner"),
            "next_command": finding.get("next_command"),
            "known_legacy_exception": True,
            "source_finding": "qa_table_sweep_v1/ready.csv",
        })
    exceptions.sort(key=lambda e: str(e.get("ticket")))
    closed_status = (
        "fechado_com_excecoes_conhecidas" if not blockers else "parcial"
    )

    return {
        "schema_version": G6_ASSESSMENT_SCHEMA_VERSION,
        "date": date,
        "ticket": "G6/D-T46 (Passo 23)",
        "policy": {
            "decision": POLICY_DECISION,
            "selected": POLICY_SELECTED,
            "justification": (
                "docs/44 G6 exige QA/QC automatizado e flags (faixas, nodata, "
                "bordas, consistencia anual, duplicatas): sweep 24 rasters sem "
                "fail, 23 warns classificados como NoData estrutural; sweep 7 "
                "tabelas sem fail; 21 achados legados de ready.csv com flag+motivo"
                "+dono+ticket, ausentes de v2/v3; ready.csv intocado; R-15/R-03 "
                "fechados e mrv-check integrado. Excecoes legadas permanecem "
                "abertas e rastreadas; qualquer fail/anomalia nao classificada "
                "ou sem dono reverte para parcial (fail-closed)."
            ),
            "legacy_table_untouched": bool(
                rf_summary.get("tables_unchanged") is True
            ),
            "mrv_complete": False,
            "note": "Fechar G6 nao fecha G2/G3/G4 nem MRV completo",
        },
        "status": closed_status,
        "g6_status": closed_status,
        "blockers": sorted(set(blockers)),
        "inputs": dict(source_hashes or {}),
        "summary": {
            "raster_sweep": {
                "n_rasters": int(raster_sweep.get("n_rasters") or 0),
                "status": raster_sweep.get("status"),
                "by_status": sweep_by_status,
                "by_flag": dict(raster_sweep.get("by_flag") or {}),
            },
            "raster_triage": {
                "n_pass_sweep": int(raster_triage.get("n_pass_sweep") or 0),
                "n_warn_or_fail": int(raster_triage.get("n_warn_or_fail") or 0),
                "n_expected": int(raster_triage.get("n_expected") or 0),
                "n_anomalies": triage_anomalies,
                "by_classification": dict(
                    raster_triage.get("by_classification") or {}
                ),
                "by_pattern": dict(raster_triage.get("by_pattern") or {}),
            },
            "table_sweep": {
                "n_tables": int(table_sweep.get("n_tables") or 0),
                "status": table_sweep.get("status"),
                "by_status": table_by_status,
                "by_flag": dict(table_sweep.get("by_flag") or {}),
                "by_table": dict(table_sweep.get("by_table") or {}),
            },
            "ready_findings": {
                "n_findings": int(rf_summary.get("n_findings") or 0),
                "by_flag": rf_by_flag,
                "by_class": dict(rf_summary.get("by_class") or {}),
                "by_ticket": dict(rf_summary.get("by_ticket") or {}),
                "exclusion_reason_counts_v3": dict(
                    rf_summary.get("exclusion_reason_counts_v3") or {}
                ),
                "v3_rows": int(rf_summary.get("v3_rows") or 0),
                "v3_max_agb_mg_ha": rf_summary.get("v3_max_agb_mg_ha"),
                "v3_n_above_600": int(rf_summary.get("v3_n_above_600") or 0),
                "v3_n_outside_domain": int(
                    rf_summary.get("v3_n_outside_domain") or 0
                ),
                "all_findings_excluded_with_reason_v3": bool(
                    rf_summary.get("all_findings_excluded_with_reason_v3")
                ),
                "tables_unchanged": bool(rf_summary.get("tables_unchanged")),
            },
        },
        "exceptions": exceptions,
        "closed_exception_tickets": sorted(
            {str(e["ticket"]) for e in exceptions if e.get("ticket")}
        ),
        "n_exceptions": len(exceptions),
        "checks": {
            "raster_sweep_no_fail": sweep_fail == 0,
            "raster_triage_all_expected": (
                triage_anomalies == 0 and not triage_unexpected
            ),
            "table_sweep_no_fail": int(table_by_status.get("fail") or 0) == 0,
            "table_findings_owned_and_ticketed": all(
                bool(f.get("owner")) and bool(f.get("ticket"))
                for f in findings_list
            ),
            "findings_are_known_legacy": all(
                bool(f.get("known_registered", False)) for f in findings_list
            ),
            "legacy_ready_table_untouched": bool(
                rf_summary.get("tables_unchanged") is True
            ),
            "legacy_findings_excluded_v3": bool(
                rf_summary.get("all_findings_excluded_with_reason_v3") is True
            ),
            "v3_clean": (
                int(rf_summary.get("v3_n_above_600") or 0) == 0
                and int(rf_summary.get("v3_n_outside_domain") or 0) == 0
            ),
            "no_blockers": not blockers,
        },
        "note": (
            "Avaliacao G6 read-only (D-T46): fechado com excecoes conhecidas "
            "legadas somente se nao houver fail/anomalia nao classificada; "
            "excecoes ficam listadas com dono/ticket; ready.csv intocado; "
            "G6 nao implica MRV completo."
        ),
    }


__all__ = [
    "G6_ASSESSMENT_SCHEMA_VERSION",
    "POLICY_DECISION",
    "POLICY_SELECTED",
    "build_g6_assessment",
]
