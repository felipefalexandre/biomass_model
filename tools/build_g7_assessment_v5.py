"""Passo 63 — gera g7_assessment_v5.json (D-T82; v4 preservado, parcial)."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
V4 = REF / "g7_assessment_v4.json"
DEFAULT_OUT = REF / "g7_assessment_v5.json"

NEW_EVIDENCE = [
    "data/reference/validation/rebuild_drill_v1.json",
    "data/reference/validation/coverage_baseline_v1.json",
    "data/reference/validation/backlog_feasibility_v2.json",
    "data/reference/validation/health_check_v1.json",
    "data/reference/validation/master_traceability_snapshots_v1.json",
    "data/reference/validation/master_traceability_snapshots_v2.json",
    "data/reference/model_card_experimental_v2.json",
    "data/reference/validation/m1_data_request_packet_v1.json",
    "data/reference/validation/operational_runbook_v2.json",
    "data/reference/validation/master_traceability_index_v4.json",
    "src/biomass_model/rebuild_drill.py",
    "src/biomass_model/coverage_baseline.py",
    "src/biomass_model/backlog_feasibility_deep.py",
    "src/biomass_model/health_check.py",
    "src/biomass_model/master_snapshots.py",
    "src/biomass_model/model_card_v2.py",
    "src/biomass_model/m1_request_packet.py",
]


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    base = json.loads(V4.read_text(encoding="utf-8"))
    v5 = copy.deepcopy(base)
    v5["schema_version"] = "gate_assessment_v5"
    v5["date"] = args.date
    v5["ticket"] = "Passo 63/D-T82 (v5; G7 permanece parcial)"
    evidence = list(v5.get("evidence") or [])
    existing = {str(e.get("ref")) for e in evidence if isinstance(e, dict)}
    for rel in NEW_EVIDENCE:
        if rel not in existing:
            evidence.append(_ev(Path(rel)))
    v5["evidence"] = evidence
    v5["status"] = "parcial"
    v5["status_maintained"] = True
    v5["notes"] = list(v5.get("notes") or []) + [
        "D-T82 v5: G7 permanece parcial; indice mestre v4 + snapshots v2 + "
        "G7 v7 (index/auditoria em docs/191/192) incorporam artefatos dos "
        "Passos 56-62; auditoria externa e G2 final pendentes; nenhum "
        "aceite/champion.",
    ]
    v5["result_note"] = {
        "passo": 63,
        "decision": "D-T82",
        "status_effect": "nenhum; G7 permanece parcial",
        "summary": "Indice mestre v4 e G7 v7 pos-commit idempotentes "
                   "incorporam rebuild drill, coverage baseline, backlog "
                   "feasibility v2, health check, snapshots historicos, "
                   "model card v2 e pacote M1; v1-v3 seguem preservados; "
                   "G2 blocked; auditoria externa/G2 final pendentes.",
        "previous_v4_preserved": True,
        "g7_v7": {
            "note": "index/audit G7 v7 versionados em docs/191/192 com "
                    "reexecucao idempotente; G7 permanece parcial.",
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(v5, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "schema_version": v5["schema_version"],
        "status": v5["status"],
        "n_evidence": len(v5["evidence"]),
        "v4_sha256": _sha256(V4),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
