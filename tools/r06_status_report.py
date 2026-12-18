"""Passo 30 — gera r06_status_v1.json (D-T53) sem sobrescrever versao existente.

Com a mesma entrada de um status anterior retorna ``no_change_no_new_status``
e nao regrava o arquivo; com mudanca real (ou --owner-requested) escreve a
nova versao no caminho informado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.validation.r06_status import build_r06_status_report

REF = Path("data/reference/validation")
DEFAULTS = {
    "ledger_v2": REF / "r06_block_ledger_v2.json",
    "retry": REF / "r06_retry_readonly_2026_12_18_v1.json",
    "packets": REF / "r06_contact_packets_v2.json",
    "runner": REF / "g2_acceptance_current_v1.json",
    "dossier": REF / "r13_r09_dossier_v1.json",
}
DEFAULT_OUT = REF / "r06_status_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ledger", default=str(DEFAULTS["ledger_v2"]))
    parser.add_argument("--retry", default=str(DEFAULTS["retry"]))
    parser.add_argument("--packets", default=str(DEFAULTS["packets"]))
    parser.add_argument("--runner", default=str(DEFAULTS["runner"]))
    parser.add_argument("--dossier", default=str(DEFAULTS["dossier"]))
    parser.add_argument("--previous-status", default=None)
    parser.add_argument("--owner-requested", action="store_true")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    paths = {
        "ledger_v2": Path(args.ledger),
        "retry": Path(args.retry),
        "packets": Path(args.packets),
        "runner": Path(args.runner),
        "dossier": Path(args.dossier),
    }
    payloads: dict[str, dict] = {}
    source_hashes: dict[str, dict] = {}
    for key, path in paths.items():
        data = json.loads(path.read_text(encoding="utf-8"))
        payloads[key] = data
        source_hashes[key] = {
            "path": path.as_posix(),
            "sha256": _sha256(path),
            "bytes": int(path.stat().st_size),
            "schema_version": data.get("schema_version"),
        }
    previous = None
    if args.previous_status:
        prev_path = Path(args.previous_status)
        previous = json.loads(prev_path.read_text(encoding="utf-8"))
    report = build_r06_status_report(
        ledger_v2=payloads["ledger_v2"], retry=payloads["retry"],
        packets=payloads["packets"], runner=payloads["runner"],
        dossier=payloads["dossier"], source_hashes=source_hashes,
        date=args.date, previous_status=previous,
        owner_requested=bool(args.owner_requested),
    )
    out = Path(args.out)
    written = False
    out_sha = _sha256(out) if out.exists() else None
    if report["change_detection"]["should_write_new_version"]:
        if out.exists() and args.previous_status is None:
            raise SystemExit(
                f"nao sobrescrever status existente {out.as_posix()}; "
                "informar nova versao de saida"
            )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        written = True
        out_sha = _sha256(out)
    print(json.dumps({
        "out": out.as_posix(),
        "out_sha256": out_sha,
        "written": written,
        "date": report["date"],
        "status": report["status"],
        "g2_closed": report["g2_closed"],
        "data_acquired_claimed": report["data_acquired_claimed"],
        "change_detection": report["change_detection"],
        "state_snapshot": report["state_snapshot"],
        "milestones": report["milestones"],
        "next_trigger": report["next_trigger"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
