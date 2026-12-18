"""Passo 26 — gera o dossie R-13/R-09 versionado (D-T49).

Le o runner G2 atual (``g2_acceptance_current_v1.json``), o protocolo
``r13_r09_acceptance_protocol_v1.json`` e referencias (conformal OOF, Produto
C v2/v1) somente para hash; sem dados reais elegiveis grava
``r13_r09_dossier_v1.json`` com ``status=blocked_without_real_data`` e campos
pendentes. Nao assina nada, nao produz numero de aceitacao, nao altera dados.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.validation.r13_r09_dossier import build_r13_r09_dossier

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "r13_r09_dossier_v1.json"
G2_ACCEPTANCE = REF / "g2_acceptance_current_v1.json"
PROTOCOL = REF / "r13_r09_acceptance_protocol_v1.json"
REFERENCES = [
    REF / "r09_conformal_aoa_v1.json",
    REF / "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json",
    REF / "produto_c_paragominas_2018_v1.json",
    REF / "g2_loso_v1.json",
]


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
    g2 = json.loads(G2_ACCEPTANCE.read_text(encoding="utf-8"))
    source_hashes = {
        G2_ACCEPTANCE.as_posix(): {
            "sha256": _sha256(G2_ACCEPTANCE),
            "bytes": int(G2_ACCEPTANCE.stat().st_size),
            "schema_version": g2.get("schema_version"),
            "role": "g2_acceptance_runner_current",
        },
        PROTOCOL.as_posix(): {
            "sha256": _sha256(PROTOCOL),
            "bytes": int(PROTOCOL.stat().st_size),
            "role": "r13_r09_acceptance_protocol",
        },
    }
    for path in REFERENCES:
        if path.exists():
            source_hashes[path.as_posix()] = {
                "sha256": _sha256(path),
                "bytes": int(path.stat().st_size),
                "role": "reference_only_not_acceptance",
            }
    dossier = build_r13_r09_dossier(
        g2_runner=g2,
        r09_metrics=None,
        r13_product=None,
        d_t7_acceptance=None,
        source_hashes=source_hashes,
        date=args.date,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(dossier, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "status": dossier["status"],
        "ready_for_signoff": dossier["ready_for_signoff"],
        "signed": dossier["signed"],
        "no_acceptance_number_produced": dossier["no_acceptance_number_produced"],
        "pending_fields": dossier["pending_fields"],
        "checks": dossier["checks"],
        "inputs": source_hashes,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
