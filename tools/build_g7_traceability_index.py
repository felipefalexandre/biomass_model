"""Passo 21 — constroi o indice versionado de rastreabilidade G7 (D-T41).

Indexa SHA-256 de todos os JSONs de ``data/reference/validation/`` e
``data/manifests/`` (exceto o proprio indice e o relatorio de auditoria),
os hashes canonicos (registry/reissue/ready) e os documentos/ADRs/model cards
exigidos. Nao altera nenhum artefato indexado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "g7_traceability_index_v1.json"

CANONICAL = [
    ("registry", "data/reference/model_registry/registry.json"),
    ("reissue_v1", "data/reference/model_registry/reissue_v1.json"),
    ("reissue_v2", "data/reference/model_registry/reissue_v2.json"),
    ("ready_r04_v3_csv", "data/processed/feature_store/biome/ready_r04_v3.csv"),
    ("ready_r04_v3_manifest",
     "data/processed/feature_store/biome/ready_r04_v3.manifest.json"),
]

REQUIRED_DOCUMENTS = [
    ("adr_readme", "ADR/README.md"),
    ("adr", "ADR/0027-hierarquia-referencia.md"),
    ("adr", "ADR/0028-produto-poligono.md"),
    ("adr", "ADR/0030-resolucao-30m-oficial.md"),
    ("adr", "ADR/0032-ingestao-canonica-inventarios.md"),
    ("adr", "ADR/0033-champion-challenger.md"),
    ("adr", "ADR/0037-chuva-merge-era5-demais-variaveis.md"),
    ("adr", "ADR/0038-regra-temporal-vegetacao-agb-total.md"),
    ("doc", "docs/130_development_unblock_roadmap.md"),
    ("doc", "docs/135_decisions_p_passo10.md"),
    ("doc", "docs/146_passo20_qa_sweep_retry_r06_drill.md"),
]

MODEL_CARDS = [
    "data/reference/validation/model_card_produto_c_paragominas_2018_v1.json",
    "data/reference/validation/model_card_produto_c_paragominas_2018_v2.json",
    "data/reference/validation/model_card_reissue_v2.json",
]

EXCLUDED = [
    "data/reference/validation/g7_traceability_index_v1.json",
    "data/reference/validation/g7_traceability_v1.json",
]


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
    parser.add_argument("--docs", default="docs")
    args = parser.parse_args(argv)
    root = Path(args.root)
    docs_texts = {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted((root / args.docs).glob("*.md"))
    }

    def documented_in(sha: str) -> list[str]:
        prefix = sha[:8]
        return [rel for rel, text in docs_texts.items() if prefix in text]

    artifacts = []
    for pattern, exclude in (
        ("data/reference/validation/*.json", {
            "data/reference/validation/g7_traceability_index_v1.json",
            "data/reference/validation/g7_traceability_v1.json",
        }),
        ("data/manifests/*.json", set()),
    ):
        for p in sorted(root.glob(pattern)):
            rel = p.relative_to(root).as_posix()
            if rel in exclude:
                continue
            sha = _sha256(p)
            artifacts.append({
                "path": rel,
                "sha256": sha,
                "bytes": int(p.stat().st_size),
                "documented_in": documented_in(sha),
            })
    canonical = []
    for role, rel in CANONICAL:
        p = root / rel
        if not p.exists():
            raise FileNotFoundError(f"canonical ausente: {rel}")
        sha = _sha256(p)
        canonical.append({
            "role": role, "path": rel, "sha256": sha,
            "bytes": int(p.stat().st_size),
            "documented_in": documented_in(sha),
        })
    required_documents = []
    for kind, rel in REQUIRED_DOCUMENTS:
        p = root / rel
        required_documents.append({
            "path": rel, "kind": kind, "exists": p.exists(),
        })
    model_cards = []
    for rel in MODEL_CARDS:
        p = root / rel
        model_cards.append({
            "path": rel, "exists": p.exists(),
            "sha256": _sha256(p) if p.exists() else None,
        })
    index = {
        "schema_version": "g7_traceability_index_v1",
        "date": args.date,
        "ticket": "G7/D-T41 (Passo 21)",
        "scope": "JSONs de data/reference/validation/ + data/manifests/; "
                 "hashes canonicos registry/reissue_v1/reissue_v2/ready_r04_v3; "
                 "ADRs/docs/model cards/changelog",
        "documented_policy": "documented_in lista docs/*.md que contem o prefixo "
                             "de 8 hex do SHA-256; artefatos sem mencao sao "
                             "inventariados como undocumented (informativo, nao "
                             "divergencia); G7 permanece parcial",
        "n_artifacts": len(artifacts),
        "artifacts": artifacts,
        "canonical_artifacts": canonical,
        "required_documents": required_documents,
        "model_cards": model_cards,
        "excluded": EXCLUDED,
    }
    out = root / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.relative_to(root).as_posix() if out.is_relative_to(root) else out.as_posix(),
        "sha256": _sha256(out),
        "n_artifacts": len(artifacts),
        "n_documented": int(sum(1 for a in artifacts if a["documented_in"])),
        "n_canonical": len(canonical),
        "n_required_documents": len(required_documents),
        "required_documents_missing": [
            d["path"] for d in required_documents if not d["exists"]
        ],
        "model_cards_missing": [c["path"] for c in model_cards if not c["exists"]],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
