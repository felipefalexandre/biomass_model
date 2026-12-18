"""Passo 28 — gera data/reference/environment_lock_v1.json (D-T50)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.environment_lock import build_environment_lock

DEFAULT_OUT = Path("data/reference/environment_lock_v1.json")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    lock = build_environment_lock(date=args.date)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lock, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "schema_version": lock["schema_version"],
        "environment": lock["environment"],
        "policy": lock["policy"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
