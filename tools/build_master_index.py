"""Passo 37 — gera master_traceability_index_v1.json + g7_assessment_v2.

Cria g7_assessment_v2.json (nota de resultado; v1 preservado; status parcial),
depois constroi o indice mestre com hashes calculados. Nao altera artefatos
historicos; G7 v4 e gerado depois (pos-commit) cobrindo tudo.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from biomass_model.master_index import (
    build_master_index,
    latest_master_index_path,
    verify_master_index,
)

REF = Path("data/reference/validation")
OUT = REF / "master_traceability_index_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=None)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--version", type=int, choices=(1, 2, 3, 4), default=4)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--index", default=None)
    args = parser.parse_args(argv)
    version = int(args.version)
    default_out = (
        OUT if version == 1
        else (REF / f"master_traceability_index_v{version}.json")
    )
    out = Path(args.out) if args.out else default_out
    if args.verify:
        if args.index:
            index_path = Path(args.index)
        else:
            index_path = latest_master_index_path(Path(".")) or default_out
        payload = json.loads(index_path.read_text(encoding="utf-8"))
        issues = verify_master_index(payload, Path("."))
        print(json.dumps({
            "index": index_path.as_posix(),
            "sha256": _sha256(index_path),
            "schema_version": payload.get("schema_version"),
            "n_entries": int(payload.get("n_entries") or len(payload.get("entries", []))),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    # g7_assessment_v2: nota de resultado, mantendo v1 e status parcial
    g7_v2_path = REF / "g7_assessment_v2.json"
    if version == 1:
        g7_v1_path = REF / "g7_assessment_v1.json"
        g7_v1 = json.loads(g7_v1_path.read_text(encoding="utf-8"))
        g7_v2 = copy.deepcopy(g7_v1)
        g7_v2["result_note"] = {
            "passo": 37,
            "decision": "D-T59",
            "status_effect": "nenhum; G7 permanece parcial (promocao exige G2 final)",
            "summary": "Indice mestre e G7 v4 incorporam artefatos dos Passos 33-38 "
                       "e 1.390 legados congelados; auditoria externa e G2 final "
                       "seguem pendentes.",
            "master_index": {
                "path": OUT.as_posix(),
                "note": "hash registrado em docs/162 e coberto pelo indice G7 v4",
            },
        }
        g7_v2_path.write_text(json.dumps(g7_v2, indent=2, ensure_ascii=False),
                              encoding="utf-8")
    index = build_master_index(Path("."), date=args.date, version=version)
    out.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    result = {
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "schema_version": index.get("schema_version"),
        "n_entries": index["n_entries"],
        "ids": [e["id"] for e in index["entries"]],
    }
    if version == 1:
        result["g7_assessment_v2_sha256"] = _sha256(g7_v2_path)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
