"""Passo 43 — gera/valida o indice de navegacao docs/169 (D-T64)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.docs_index import (
    discover_docs,
    generate_docs_index_markdown,
    validate_docs_index,
)

ROOT = Path(".")
DEFAULT_OUT = Path("docs/169_docs_index_consolidation.md")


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
    args = parser.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    if args.verify:
        text = out.read_text(encoding="utf-8")
        issues = validate_docs_index(text, root / "docs")
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
            "n_docs": len(discover_docs(root / "docs")),
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    markdown = generate_docs_index_markdown(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown, encoding="utf-8")
    issues = validate_docs_index(markdown, root / "docs")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "n_docs": len(discover_docs(root / "docs")),
        "status": "ok" if not issues else "divergente",
        "n_issues": len(issues),
        "issues": issues[:10],
    }, indent=2, ensure_ascii=False))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
