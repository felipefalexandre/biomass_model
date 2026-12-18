"""Passo 41 — gera/verifica dataset card experimental de ready_r04_v3 (D-T62)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.dataset_card import build_dataset_card, verify_dataset_card

REF = Path("data/reference")
DEFAULT_OUT = REF / "dataset_card_ready_r04_v3_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--card", default=None)
    args = parser.parse_args(argv)
    root = Path(args.root)
    if args.verify:
        card_path = Path(args.card) if args.card else Path(args.out)
        if not card_path.is_absolute():
            card_path = root / card_path
        card = json.loads(card_path.read_text(encoding="utf-8"))
        issues = verify_dataset_card(card, root)
        print(json.dumps({
            "card": card_path.as_posix(),
            "sha256": _sha256(card_path),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    card = build_dataset_card(root, date=args.date)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    issues = verify_dataset_card(card, root)
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "schema_version": card["schema_version"],
        "n_rows": card["scope"]["n_rows"],
        "n_columns": card["scope"]["n_columns"],
        "source_counts": card["scope"]["source_counts"],
        "experimental": card["experimental"],
        "champion": card["champion"],
        "status": "ok" if not issues else "divergente",
        "n_issues": len(issues),
    }, indent=2, ensure_ascii=False))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
