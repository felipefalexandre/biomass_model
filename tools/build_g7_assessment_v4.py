"""Passo 54 — gera g7_assessment_v4.json (D-T74; v3 preservado, parcial)."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
V3 = REF / "g7_assessment_v3.json"
DEFAULT_OUT = REF / "g7_assessment_v4.json"


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ev(path: Path) -> dict:
    return {
        "ref": path.as_posix(),
        "exists": path.exists(),
        "sha256": _sha256(path),
        "bytes": int(path.stat().st_size) if path.exists() else None,
    }


NEW_EVIDENCE = [
    "data/reference/validation/open_decisions_v2.json",
    "data/reference/validation/gate_closure_gaps_v1.json",
    "data/reference/validation/data_integrity_monitor_v1.json",
    "data/reference/validation/dependency_audit_v1.json",
    "src/biomass_model/decision_triage.py",
    "tools/triage_open_decisions.py",
    "src/biomass_model/pre_commit_hook.py",
    "tools/pre_commit_check.py",
    "src/biomass_model/m1_playbook_drill.py",
    "tools/m1_playbook_drill.py",
    "src/biomass_model/gate_gaps.py",
    "tools/gate_closure_gaps.py",
    "src/biomass_model/integrity_monitor.py",
    "tools/integrity_monitor.py",
    "src/biomass_model/dependency_audit.py",
    "tools/dependency_audit.py",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    base = json.loads(V3.read_text(encoding="utf-8"))
    v4 = copy.deepcopy(base)
    v4["schema_version"] = "gate_assessment_v4"
    v4["date"] = args.date
    v4["ticket"] = "Passo 54/D-T74 (v4; G7 permanece parcial)"
    evidence = list(v4.get("evidence") or [])
    existing_refs = {str(e.get("ref")) for e in evidence if isinstance(e, dict)}
    for rel in NEW_EVIDENCE:
        if rel not in existing_refs:
            evidence.append(_ev(Path(rel)))
    v4["evidence"] = evidence
    v4["status"] = "parcial"
    v4["status_maintained"] = True
    v4["notes"] = list(v4.get("notes") or []) + [
        "D-T74 v4: G7 permanece parcial; indice mestre v3 e G7 v6 (index/"
        "auditoria versionados em docs/181/182) incorporam artefatos dos "
        "Passos 48-53; auditoria externa e G2 final pendentes; nenhum "
        "aceite/champion.",
    ]
    v4["result_note"] = {
        "passo": 54,
        "decision": "D-T74",
        "status_effect": "nenhum; G7 permanece parcial",
        "summary": "Indice mestre v3 + G7 v6 pos-commit idempotentes "
                   "incorporam open_decisions_v2, hook, drill, gaps, monitor "
                   "de integridade e auditoria de dependencias; 14 decisoes "
                   "documentais fechadas com evidencia; G2 blocked; auditoria "
                   "externa e G2 final pendentes.",
        "previous_v3_preserved": True,
        "g7_v6": {
            "note": "index/audit G7 v6 versionados em docs/181/182 com "
                    "reexecucao idempotente; G7 permanece parcial.",
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(v4, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "schema_version": v4["schema_version"],
        "status": v4["status"],
        "n_evidence": len(v4["evidence"]),
        "v3_sha256": _sha256(V3),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
