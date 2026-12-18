"""Passo 28 — compara runtime vs environment_lock (status ok|drift)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.environment_lock import check_environment_lock

DEFAULT_LOCK = Path("data/reference/environment_lock_v1.json")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lock", default=str(DEFAULT_LOCK))
    parser.add_argument("--out", default=None)
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    lock_path = Path(args.lock)
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    report = check_environment_lock(lock, date=args.date)
    report["lock"] = {
        "path": lock_path.as_posix(),
        "sha256": _sha256(lock_path),
    }
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        report["out_sha256"] = _sha256(out)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
