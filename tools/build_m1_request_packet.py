"""Passo 62 — gera/valida pacote de especificacao de dados M1 (D-T81)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.m1_request_packet import (  # noqa: E402
    DEFAULT_PATH,
    build_m1_request_packet,
    validate_m1_request_packet,
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default=DEFAULT_PATH)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    if args.verify:
        packet = json.loads(out.read_text(encoding="utf-8"))
        issues = validate_m1_request_packet(packet, root)
        print(json.dumps({
            "out": out.as_posix(), "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues), "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    packet = build_m1_request_packet(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(packet, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(), "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "schema_version": packet["schema_version"],
        "sent": packet["sent"],
        "sent_at": packet["sent_at"],
        "g2_closed": packet["g2_closed"],
        "contact_packets_sha256": packet["contact_packets_preserved"]["sha256"],
        "all_follow_up_not_sent": packet["contact_packets_preserved"][
            "all_follow_up_not_sent"
        ],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
