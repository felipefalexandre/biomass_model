"""Passo 21/22 — auditoria read-only de rastreabilidade G7 (D-T41/D-T44).

Le o indice versionado (v1 ou v2), confere hashes dos JSONs de
``data/reference/validation/`` e ``data/manifests/``, hashes canonicos,
documentos/ADRs/model cards/changelog, mencoes em docs e estado git de
``data/``; grava o relatorio de auditoria (``g7_traceability_v1.json`` ou
``g7_traceability_v2.json`` conforme o indice). G7 permanece parcial.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.audit_g7 import audit_g7_traceability

REF = Path("data/reference/validation")
DEFAULT_INDEX = REF / "g7_traceability_index_v1.json"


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
    parser.add_argument("--index", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--root", default=".")
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--no-git", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    index_arg = args.index
    if index_arg is None:
        for version in (7, 6, 5, 4, 3, 2):
            candidate = root / (REF / f"g7_traceability_index_v{version}.json")
            if candidate.exists():
                index_arg = (REF / f"g7_traceability_index_v{version}.json").as_posix()
                break
        if index_arg is None:
            index_arg = DEFAULT_INDEX.as_posix()
    index_path = Path(index_arg)
    index_abs = index_path if index_path.is_absolute() else root / index_path
    index_payload = json.loads(index_abs.read_text(encoding="utf-8"))
    schema = index_payload.get("schema_version")
    is_v2 = schema in {
        "g7_traceability_index_v2", "g7_traceability_index_v3",
        "g7_traceability_index_v4", "g7_traceability_index_v5",
        "g7_traceability_index_v6", "g7_traceability_index_v7",
    }
    is_v3 = schema in {
        "g7_traceability_index_v3", "g7_traceability_index_v4",
        "g7_traceability_index_v5", "g7_traceability_index_v6",
        "g7_traceability_index_v7",
    }
    is_v4 = schema in {
        "g7_traceability_index_v4", "g7_traceability_index_v5",
        "g7_traceability_index_v6", "g7_traceability_index_v7",
    }
    is_v5 = schema in {
        "g7_traceability_index_v5", "g7_traceability_index_v6",
        "g7_traceability_index_v7",
    }
    is_v6 = schema in {
        "g7_traceability_index_v6", "g7_traceability_index_v7",
    }
    is_v7 = schema == "g7_traceability_index_v7"
    out_arg = args.out
    if out_arg is None:
        out_arg = (
            (REF / "g7_traceability_v7.json").as_posix() if is_v7
            else ((REF / "g7_traceability_v6.json").as_posix() if is_v6
                  else ((REF / "g7_traceability_v5.json").as_posix() if is_v5
                        else ((REF / "g7_traceability_v4.json").as_posix() if is_v4
                              else ((REF / "g7_traceability_v3.json").as_posix() if is_v3
                                    else ((REF / "g7_traceability_v2.json").as_posix() if is_v2
                                          else (REF / "g7_traceability_v1.json").as_posix())))))
        )
    report = audit_g7_traceability(
        index_arg, root=root, check_git=not args.no_git, date=args.date,
    )
    checks_ok = bool(report.get("checks")) and all(report["checks"].values())
    if args.check_only:
        print(json.dumps({
            "check_only": True,
            "wrote_report": False,
            "schema_version": report["schema_version"],
            "status": report["status"],
            "g7_status": report["g7_status"],
            "index": report["index"],
            "n_files_checked": report["n_files_checked"],
            "n_legacy_checked": report["n_legacy_checked"],
            "checks": report["checks"],
            "n_divergences": {
                "missing": len(report["divergences"]["missing"]),
                "hash_mismatches": len(report["divergences"]["hash_mismatches"]),
                "documented_or_card_mismatches": len(
                    report["divergences"]["documented_or_card_mismatches"]
                ),
                "unindexed_files": len(report["divergences"]["unindexed_files"]),
                "historical_artifacts_altered": bool(
                    report["divergences"]["historical_artifacts_altered"]
                ),
            },
        }, indent=2, ensure_ascii=False, default=str))
        ok = report["status"] == "ok" and checks_ok
        return 0 if ok else 1
    out = Path(out_arg)
    if not out.is_absolute():
        out = root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "schema_version": report["schema_version"],
        "status": report["status"],
        "g7_status": report["g7_status"],
        "index": report["index"],
        "n_files_checked": report["n_files_checked"],
        "n_legacy_checked": report["n_legacy_checked"],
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
        "legacy_undocumented_count": report["legacy_undocumented_count"],
        "legacy_divergences": report["legacy_divergences"],
        "model_cards": report["model_cards"],
        "excluded": report["excluded"],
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
