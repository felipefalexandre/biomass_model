"""Passo 29 — gera os 6 assessments de portão (D-T51/D-T52).

Le artefatos versionados (read-only) e grava em data/reference/validation/:
g0_assessment_v1.json, g1_assessment_v1.json, g3_assessment_v1.json,
g4_assessment_v1.json, g5_assessment_v1.json, g7_assessment_v1.json.
Nenhum artefato historico e alterado; nenhum portao e declarado completo
para MRV; G2/G6 continuam com seus artefatos proprios.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

import pandas as pd

from biomass_model.assess_gates import (
    assess_g0,
    assess_g1,
    assess_g3,
    assess_g4,
    assess_g5,
    assess_g7,
    validate_status_transition,
)
from biomass_model.environment_lock import check_environment_lock
from biomass_model.inventory.tree_sources import TREE_SOURCE_SCHEMA_VERSION
from biomass_model.vegetation_mask import canonical_domain_classes

REF = Path("data/reference/validation")
READY_V3 = Path("data/processed/feature_store/biome/ready_r04_v3.csv")
READY_LEGACY = Path("data/processed/feature_store/biome/ready.csv")
MANIFEST_V3 = REF / "ready_r04_v3.manifest.json"
G6_ASSESSMENT = REF / "g6_assessment_v1.json"
R09_CONFORMAL = REF / "r09_conformal_aoa_v1.json"
DOSSIER = REF / "r13_r09_dossier_v1.json"
G2_ACCEPTANCE = REF / "g2_acceptance_current_v1.json"
PROTOCOL = REF / "r13_r09_acceptance_protocol_v1.json"
REISSUE_V2 = Path("data/reference/model_registry/reissue_v2.json")
REGISTRY = Path("data/reference/model_registry/registry.json")
PRODUTO_C_V2 = REF / "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json"
R24_A = REF / "r24_ibge_fitofisionomia_v1.json"
R24_B = REF / "r24_ibge_par2018_map42_v1.json"
ENV_LOCK = Path("data/reference/environment_lock_v1.json")
DRILL_V2 = REF / "reproducibility_drill_v2.json"
G7_INDEX = REF / "g7_traceability_index_v2.json"
G7_AUDIT = REF / "g7_traceability_v2.json"
CARD_PATHS = [
    REF / "model_card_produto_c_paragominas_2018_v1.json",
    REF / "model_card_produto_c_paragominas_2018_v2.json",
    REF / "model_card_reissue_v2.json",
]
ADR_PATHS = [
    "ADR/README.md",
    "ADR/0027-hierarquia-referencia.md",
    "ADR/0028-produto-poligono.md",
    "ADR/0030-resolucao-30m-oficial.md",
    "ADR/0032-ingestao-canonica-inventarios.md",
    "ADR/0033-champion-challenger.md",
    "ADR/0038-regra-temporal-vegetacao-agb-total.md",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ev(path: Path | str) -> dict:
    p = Path(path)
    return {
        "ref": p.as_posix(),
        "exists": p.exists(),
        "sha256": _sha256(p) if p.exists() else None,
        "bytes": int(p.stat().st_size) if p.exists() else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--version", type=int, choices=(1, 3), default=3)
    parser.add_argument("--only", default=None,
                        help="lista de portoes separada por virgula (ex.: G7)")
    parser.add_argument("--tests-passed", type=int, required=True)
    parser.add_argument("--tests-failed", type=int, default=0)
    parser.add_argument("--tests-errors", type=int, default=0)
    parser.add_argument("--tests-skipped", type=int, default=0)
    parser.add_argument("--junit-sha256", required=True)
    parser.add_argument("--min-required-tests", type=int, default=379)
    args = parser.parse_args(argv)

    cards_full = []
    cards_payload = []
    for path in CARD_PATHS:
        data = json.loads(path.read_text(encoding="utf-8"))
        status = dict(data.get("status") or {})
        card = {
            "path": path.as_posix(),
            "sha256": _sha256(path),
            "experimental": bool(status.get("experimental")),
            "champion": bool(status.get("champion")),
            "mrv_ready": bool(status.get("mrv_ready")),
            "changelog_entries": len(data.get("changelog") or []),
            "limitations_count": len(data.get("limitations") or []),
        }
        cards_full.append(card)
        cards_payload.append(card)

    g0_evidence = [_ev(p) for p in CARD_PATHS] + [
        _ev(p) for p in ADR_PATHS if Path(p).exists()
    ]
    g0 = assess_g0(cards_payload, evidence=g0_evidence)

    v3 = pd.read_csv(READY_V3, low_memory=False)
    total = pd.to_numeric(v3["agb_total_mg_ha"], errors="coerce")
    manifest = json.loads(MANIFEST_V3.read_text(encoding="utf-8"))
    plausibility_manifest = dict(manifest.get("plausibility") or {})
    drill = json.loads(DRILL_V2.read_text(encoding="utf-8"))
    g6_payload = json.loads(G6_ASSESSMENT.read_text(encoding="utf-8"))
    export = {
        "rows": int(len(v3)),
        "sha256": _sha256(READY_V3),
        "manifest_exists": MANIFEST_V3.exists(),
        "manifest_sha256": _sha256(MANIFEST_V3),
    }
    plausibility = {
        "n_flagged": int(plausibility_manifest.get("n_flagged") or 0),
        "observed_min_mg_ha": float(total.min()),
        "observed_max_mg_ha": float(total.max()),
        "min_allowed_mg_ha": float(plausibility_manifest.get("min_mg_ha", 0.1)),
        "max_allowed_mg_ha": float(plausibility_manifest.get("max_mg_ha", 500.0)),
        "manifest_n": plausibility_manifest.get("n"),
        "manifest_value_col": plausibility_manifest.get("value_col"),
    }
    provenance = {
        "licenses_present": bool(
            "license" in v3.columns and v3["license"].notna().all()
        ),
        "class_provenance": bool(manifest.get("class_provenance")),
        "tree_source_schema": TREE_SOURCE_SCHEMA_VERSION,
        "record_hash_stable": bool(
            (drill.get("record_hash_stability") or {}).get("stable") is True
        ),
    }
    g1_evidence = [
        _ev(READY_V3), _ev(MANIFEST_V3), _ev(G6_ASSESSMENT), _ev(DRILL_V2),
        _ev(READY_LEGACY),
    ]
    g1 = assess_g1(
        export, plausibility, provenance,
        str(g6_payload.get("status")),
        list(g6_payload.get("exceptions") or []),
        evidence=g1_evidence,
    )

    conf = json.loads(R09_CONFORMAL.read_text(encoding="utf-8"))
    dossier = json.loads(DOSSIER.read_text(encoding="utf-8"))
    g2 = json.loads(G2_ACCEPTANCE.read_text(encoding="utf-8"))
    conformal_summary = {
        "present": True,
        "n": int(conf.get("n") or 0),
        "cv_plus_coverage": (conf.get("cv_plus") or {}).get("overall", {}).get("coverage"),
        "cv_plus_width": (conf.get("cv_plus") or {}).get("overall", {}).get("width"),
        "grouped_coverage": (conf.get("grouped_conformal") or {}).get("overall", {}).get("coverage"),
        "grouped_width": (conf.get("grouped_conformal") or {}).get("overall", {}).get("width"),
        "cross_coverage": (conf.get("cross_conformal") or {}).get("overall", {}).get("coverage"),
        "cross_width": (conf.get("cross_conformal") or {}).get("overall", {}).get("width"),
        "includes_reference_alometry_error": False,
        "limitations": conf.get("limitations"),
    }
    g3_evidence = [
        _ev(R09_CONFORMAL), _ev(PROTOCOL), _ev(DOSSIER), _ev(G2_ACCEPTANCE),
    ]
    g3 = assess_g3(
        conformal_summary, d_t17_active=True, dossier=dossier,
        evidence=g3_evidence,
    )

    reissue = json.loads(REISSUE_V2.read_text(encoding="utf-8"))
    produtos = json.loads(PRODUTO_C_V2.read_text(encoding="utf-8"))
    canonical = list(canonical_domain_classes())
    domains_ok = bool(reissue.get("models")) and all(
        sorted(int(c) for c in (m.get("domain_classes") or []))
        == sorted(int(c) for c in canonical)
        and m.get("domain_kind") == "canonical"
        for m in reissue.get("models", [])
    )
    present_classes = sorted(
        int(c) for c in pd.to_numeric(v3["mapbiomas_class"], errors="coerce")
        .dropna().astype(int).unique()
    )
    classes_without = len(set(int(c) for c in canonical) - set(present_classes))
    support_policy = dict(reissue.get("support_policy") or {})
    r24_templates = [
        {"path": p.as_posix(), "sha256": _sha256(p), "exists": p.exists()}
        for p in (R24_A, R24_B)
    ]
    ibge = {
        "templates_covered": int(sum(1 for t in r24_templates if t["exists"])),
        "templates": r24_templates,
        "fitofisionomia_source": produtos.get("fitofisionomia_source"),
    }
    aoa_data = dict(conf.get("aoa") or {})
    aoa = {
        "calibrated_error_rates": False,
        "signal_only": True,
        "coverage_fraction": aoa_data.get("coverage_fraction"),
        "error_ratio_outside_inside": aoa_data.get("error_ratio_outside_inside"),
        "note": "AOA apenas sinaliza; sem validacao independente/taxa de erro calibrada",
    }
    domain = {
        "canonical_classes_count": len(canonical),
        "contract_version": reissue.get("reissue_version"),
        "fail_closed": bool(domains_ok),
    }
    support = {
        "policy": support_policy.get("version"),
        "min_n": support_policy.get("min_support_n"),
        "unsupported_declared": bool(produtos.get("unsupported_classes")),
        "classes_without_support": classes_without,
        "classes_present_count": len(present_classes),
    }
    g4_evidence = [
        _ev(REISSUE_V2), _ev(R24_A), _ev(R24_B), _ev(PRODUTO_C_V2),
        _ev(R09_CONFORMAL), _ev(G6_ASSESSMENT),
    ]
    g4 = assess_g4(domain, support, ibge, aoa, evidence=g4_evidence)

    lock_payload = json.loads(ENV_LOCK.read_text(encoding="utf-8"))
    lock_check = check_environment_lock(lock_payload, date=args.date)
    lock_check["lock"] = {
        "path": ENV_LOCK.as_posix(), "sha256": _sha256(ENV_LOCK),
    }
    tests = {
        "passed": int(args.tests_passed),
        "failed": int(args.tests_failed),
        "errors": int(args.tests_errors),
        "skipped": int(args.tests_skipped),
        "min_required": int(args.min_required_tests),
        "junit_sha256": str(args.junit_sha256),
        "suite_status": "green" if (
            args.tests_failed == 0 and args.tests_errors == 0
            and args.tests_skipped == 0
            and args.tests_passed >= args.min_required_tests
        ) else "not_green",
    }
    g5_evidence = [
        _ev(ENV_LOCK), _ev(DRILL_V2), _ev(REGISTRY),
        _ev("src/biomass_model/reproducibility.py"),
        _ev("src/biomass_model/environment_lock.py"),
    ]
    g5 = assess_g5(
        lock={"path": ENV_LOCK.as_posix(), "sha256": _sha256(ENV_LOCK),
              "schema_version": lock_payload.get("schema_version")},
        lock_check=lock_check, drill=drill, tests=tests,
        evidence=g5_evidence,
    )
    g5["tests_summary"] = tests

    idx = json.loads(G7_INDEX.read_text(encoding="utf-8"))
    aud = json.loads(G7_AUDIT.read_text(encoding="utf-8"))
    index_info = {
        "path": G7_INDEX.as_posix(),
        "sha256": _sha256(G7_INDEX),
        "schema_version": idx.get("schema_version"),
        "n_artifacts": idx.get("n_artifacts"),
    }
    audit_info = {
        "path": G7_AUDIT.as_posix(),
        "sha256": _sha256(G7_AUDIT),
        "status": aud.get("status"),
        "g7_status": aud.get("g7_status"),
        "checks": aud.get("checks"),
    }
    g7_evidence = [
        _ev(G7_INDEX), _ev(G7_AUDIT), _ev(REGISTRY),
    ] + [_ev(p) for p in CARD_PATHS]
    g7 = assess_g7(
        index_info, audit_info, cards_payload,
        g2_closed=bool(g2.get("g2_closed")), external_audit_done=False,
        evidence=g7_evidence,
    )

    outputs = {
        "g0_assessment_v1.json": g0,
        "g1_assessment_v1.json": g1,
        "g3_assessment_v1.json": g3,
        "g4_assessment_v1.json": g4,
        "g5_assessment_v1.json": g5,
        "g7_assessment_v1.json": g7,
    }
    summary = {}
    if args.version == 1:
        for name, payload in outputs.items():
            out = REF / name
            out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            summary[name] = {
                "sha256": _sha256(out),
                "gate": payload["gate"],
                "status": payload["status"],
                "requested_status": payload["requested_status"],
                "n_blockers": len(payload["blockers"]),
                "n_exceptions": len(payload["exceptions"]),
                "n_evidence": len(payload["evidence"]),
            }
        print(json.dumps({"date": args.date, "outputs": summary, "tests": tests},
                         indent=2, ensure_ascii=False))
        return 0

    # ---- versao 3 (D-T65, Passo 44): status mantido + evidencia nova ----
    from biomass_model.process_guards import latest_g7_index_path

    base_by_gate: dict[str, dict] = {
        "G0": g0, "G1": g1, "G3": g3, "G4": g4, "G5": g5, "G7": g7,
    }
    # G7 assessment v3 cita o ultimo par G7 completo ANTERIOR ao G7 v5
    # (v4); o indice v5 e construido depois do Passo 44/46 e inclui este
    # assessment, evitando auto-referencia circular.
    latest_idx_path = G7_INDEX
    latest_audit_path = G7_AUDIT
    for candidate_version in (4, 3, 2):
        candidate_idx = REF / f"g7_traceability_index_v{candidate_version}.json"
        candidate_aud = REF / f"g7_traceability_v{candidate_version}.json"
        if candidate_idx.exists() and candidate_aud.exists():
            latest_idx_path = candidate_idx
            latest_audit_path = candidate_aud
            break
    if latest_idx_path.exists() and latest_audit_path.exists():
        idx3 = json.loads(latest_idx_path.read_text(encoding="utf-8"))
        aud3 = json.loads(latest_audit_path.read_text(encoding="utf-8"))
        index_info3 = {
            "path": latest_idx_path.as_posix(),
            "sha256": _sha256(latest_idx_path),
            "schema_version": idx3.get("schema_version"),
            "n_artifacts": idx3.get("n_artifacts"),
        }
        audit_info3 = {
            "path": latest_audit_path.as_posix(),
            "sha256": _sha256(latest_audit_path),
            "status": aud3.get("status"),
            "g7_status": aud3.get("g7_status"),
            "checks": aud3.get("checks"),
        }
        g7_ev3 = [
            _ev(latest_idx_path), _ev(latest_audit_path), _ev(REGISTRY),
        ] + [_ev(p) for p in CARD_PATHS]
        base_by_gate["G7"] = assess_g7(
            index_info3, audit_info3, cards_payload,
            g2_closed=bool(g2.get("g2_closed")), external_audit_done=False,
            evidence=g7_ev3,
        )
    g6_payload = json.loads(
        (REF / "g6_assessment_v1.json").read_text(encoding="utf-8")
    )
    base_by_gate["G6"] = g6_payload

    new_evidence_paths = [
        "tools/ci_local.py",
        "src/biomass_model/ci_policy.py",
        "tests/test_ci_local.py",
        "data/reference/dataset_card_ready_r04_v3_v1.json",
        "data/reference/validation/coords_preflight_v1.json",
        "docs/169_docs_index_consolidation.md",
    ]
    new_evidence = []
    for rel in new_evidence_paths:
        ev = _ev(rel)
        if not ev["exists"]:
            raise ValueError(f"evidencia nova ausente: {rel}")
        new_evidence.append(ev)

    selected_gates = list(base_by_gate)
    if args.only:
        selected_gates = [
            g.strip().upper() for g in str(args.only).split(",") if g.strip()
        ]
        unknown = [g for g in selected_gates if g not in base_by_gate]
        if unknown:
            raise ValueError(f"portoes desconhecidos em --only: {unknown}")

    for gate in selected_gates:
        base = base_by_gate[gate]
        payload = copy.deepcopy(base)
        payload["schema_version"] = "gate_assessment_v3"
        payload["ticket"] = (
            "Passo 44/D-T65 (v3; G6/D-T46 mantido)" if gate == "G6"
            else "Passo 44/D-T65 (v3)"
        )
        payload.setdefault("gate", gate)
        payload["evidence"] = list(payload.get("evidence") or []) + new_evidence
        payload["notes"] = list(payload.get("notes") or []) + [
            "D-T65 v3: status mantido com nota nova; evidencias novas "
            "(CI, dataset card, preflight, docs/169) com sha256 anexadas; "
            "nenhum portao fecha para MRV."
        ]
        payload["status_maintained"] = True
        if gate == "G7":
            payload["result_note"] = {
                "passo": 46,
                "decision": "D-T67",
                "status_effect": "nenhum; G7 permanece parcial",
                "summary": "Indice mestre v2 inclui CI, dataset card, "
                           "preflight, docs/169, assessments v3 e "
                           "open_decisions; G7 v5 (index/auditoria "
                           "versionados em docs/172/173) mantem 1.445+ "
                           "legados congelados; auditoria externa e G2 "
                           "final seguem pendentes.",
                "master_index_v2": {
                    "path": "data/reference/validation/"
                            "master_traceability_index_v2.json",
                    "note": "hash registrado em docs/172 e coberto pelo "
                            "indice/auditoria G7 v5; sem auto-referencia "
                            "neste assessment.",
                },
                "g7_v5": {
                    "note": "indice/auditoria G7 v5 pos-commit idempotentes; "
                            "hashes em docs/172/173; G7 permanece parcial.",
                },
            }
        # transicao fail-closed contra a versao anterior mais recente (< v3)
        previous: dict | None = None
        previous_version = 0
        for candidate in REF.glob(f"{gate.lower()}_assessment_v*.json"):
            try:
                version = int(candidate.stem.rsplit("_v", 1)[1])
            except (IndexError, ValueError):
                continue
            if 1 <= version < 3 and version > previous_version:
                previous_version = version
                previous = json.loads(candidate.read_text(encoding="utf-8"))
        if previous is not None:
            prev_status = str(previous.get("status"))
            justification = (
                "D-T65 v3: status mantido com nota e evidencia nova"
                if prev_status == str(payload.get("status"))
                else "D-T65 v3: revisao com evidencia nova CI/dataset card/"
                     "preflight/docs index"
            )
            validate_status_transition(
                prev_status, str(payload.get("status")),
                previous_evidence=list(previous.get("evidence") or []),
                new_evidence=new_evidence, justification=justification,
            )
        out = REF / f"{gate.lower()}_assessment_v3.json"
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        summary[out.name] = {
            "sha256": _sha256(out),
            "bytes": int(out.stat().st_size),
            "gate": payload.get("gate"),
            "status": payload.get("status"),
            "requested_status": payload.get("requested_status"),
            "n_blockers": len(payload.get("blockers") or []),
            "n_exceptions": len(payload.get("exceptions") or []),
            "n_evidence": len(payload.get("evidence") or []),
        }
    print(json.dumps({
        "date": args.date, "version": args.version,
        "outputs": summary, "tests": tests,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
