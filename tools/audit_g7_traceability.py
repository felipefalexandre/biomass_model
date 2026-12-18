"""Passo 21 — auditoria read-only de rastreabilidade G7 (D-T41).

Le ``data/reference/validation/g7_traceability_index_v1.json``, confere hashes
dos JSONs de ``data/reference/validation/`` e ``data/manifests/``, hashes
canonicos, documentos/ADRs/model cards/changelog, mencoes em docs e estado git
de ``data/``; grava ``data/reference/validation/g7_traceability_v1.json``.
G7 permanece parcial (promocao justificada so com G2 final).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.audit_g7 import audit_g7_traceability

REF = Path("data/reference/validation")
DEFAULT_INDEX = REF / "g7_traceability_index_v1.json"
DEFAULT_OUT = REF / "g7_traceability_v1.json"


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--index", default=str(DEFAULT_INDEX))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--root", default=".")
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--no-git", action="store_true")
    args = parser.parse_args(argv)
    report = audit_g7_traceability(
        args.index, root=args.root, check_git=not args.no_git, date=args.date,
    )
    out = Path(args.out)
    if not out.is_absolute():
        out = Path(args.root) / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "status": report["status"],
        "g7_status": report["g7_status"],
        "index": report["index"],
        "n_files_checked": report["n_files_checked"],
        "n_documents_checked": report["n_documents_checked"],
        "n_model_cards_checked": report["n_model_cards_checked"],
        "checks": report["checks"],
        "n_missing": len(report["divergences"]["missing"]),
        "n_hash_mismatches": len(report["divergences"]["hash_mismatches"]),
        "n_documented_mismatches": len(
            report["divergences"]["documented_or_card_mismatches"]
        ),
        "n_unindexed_files": len(report["divergences"]["unindexed_files"]),
        "n_undocumented_artifacts": len(report["undocumented_artifacts"]),
        "undocumented_validation_artifacts": [
            p for p in report["undocumented_artifacts"]
            if p.startswith("data/reference/validation/")
        ],
        "undocumented_manifests_count": int(sum(
            1 for p in report["undocumented_artifacts"]
            if p.startswith("data/manifests/")
        )),
        "model_cards": report["model_cards"],
        "git_state": {
            "checked": report["git_state"].get("checked"),
            "available": report["git_state"].get("available"),
            "tracked_modified": report["git_state"].get("tracked_modified"),
            "diff_names": report["git_state"].get("diff_names"),
            "untracked_count": report["git_state"].get("untracked_count"),
            "untracked_new_files": report["git_state"].get("untracked_new_files"),
            "historical_artifacts_altered": report["git_state"].get(
                "historical_artifacts_altered"
            ),
        },
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
