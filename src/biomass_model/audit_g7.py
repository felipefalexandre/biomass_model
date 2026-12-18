"""Auditoria read-only de rastreabilidade G7 (D-T41).

Confere um indice versionado (``g7_traceability_index_v1.json``) contra os
arquivos reais: JSONs de ``data/reference/validation/`` e ``data/manifests/``,
hashes canonicos (registry/reissue/ready), documentos/ADRs/model cards/
changelog referenciados, mencoes de hash em ``docs/NNN`` e estado git de
``data/`` (sem alterar nenhum artefato). G7 permanece parcial: promocao
justificada so com G2 final.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TRACEABILITY_SCHEMA_VERSION = "g7_traceability_v1"
TRACEABILITY_V2_SCHEMA_VERSION = "g7_traceability_v2"
TRACEABILITY_V3_SCHEMA_VERSION = "g7_traceability_v3"
TRACEABILITY_V4_SCHEMA_VERSION = "g7_traceability_v4"
TRACEABILITY_V5_SCHEMA_VERSION = "g7_traceability_v5"
TRACEABILITY_V6_SCHEMA_VERSION = "g7_traceability_v6"
TRACEABILITY_V7_SCHEMA_VERSION = "g7_traceability_v7"
VALID_INDEX_SCHEMAS = (
    "g7_traceability_index_v1",
    "g7_traceability_index_v2",
    "g7_traceability_index_v3",
    "g7_traceability_index_v4",
    "g7_traceability_index_v5",
    "g7_traceability_index_v6",
    "g7_traceability_index_v7",
)


def _sha256_file(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(root: Path, args: list[str]) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        return int(completed.returncode), (completed.stdout or "")
    except Exception as exc:  # noqa: BLE001
        return 1, f"git_error: {type(exc).__name__}: {exc}"


def _git_state(root: Path) -> dict[str, Any]:
    rc_status, status_out = _git(
        root, ["status", "--porcelain", "--", "data/"]
    )
    rc_diff, diff_out = _git(root, ["diff", "--name-only", "--", "data/"])
    rc_cached, cached_out = _git(
        root, ["diff", "--cached", "--name-only", "--", "data/"]
    )
    lines = [ln for ln in status_out.splitlines() if ln.strip()]
    tracked_modified = sorted({
        ln[3:].strip().strip('"') for ln in lines
        if not ln.startswith("??")
    })
    untracked = sorted({
        ln[3:].strip().strip('"') for ln in lines if ln.startswith("??")
    })
    diff_names = sorted({
        ln.strip() for ln in (diff_out.splitlines() + cached_out.splitlines())
        if ln.strip()
    })
    available = rc_status == 0 and rc_diff == 0 and rc_cached == 0
    return {
        "checked": True,
        "available": available,
        "returncodes": {
            "status": rc_status, "diff": rc_diff, "diff_cached": rc_cached,
        },
        "status_porcelain_data": lines,
        "tracked_modified": tracked_modified,
        "diff_names": diff_names,
        "untracked_new_files": untracked,
        "untracked_count": len(untracked),
        "historical_artifacts_altered": bool(tracked_modified or diff_names),
        "note": "novos arquivos '??' em data/ sao evidencia nova, nao alteracao "
                "de artefato historico; qualquer modificacao rastreada e divergencia",
    }


def audit_g7_traceability(
    index_path: str | Path,
    *,
    root: str | Path = ".",
    check_git: bool = True,
    date: str | None = None,
) -> dict[str, Any]:
    """Executa a auditoria G7 sem escrever/alterar nenhum artefato."""
    root_p = Path(root)
    index_p = Path(index_path)
    if not index_p.is_absolute():
        index_p = root_p / index_p
    index = json.loads(index_p.read_text(encoding="utf-8"))
    date = date or datetime.now(timezone.utc).date().isoformat()
    if index.get("schema_version") not in VALID_INDEX_SCHEMAS:
        raise ValueError(
            f"indice G7 invalido: {index.get('schema_version')!r}"
        )
    is_v2 = index.get("schema_version") in {
        "g7_traceability_index_v2", "g7_traceability_index_v3",
        "g7_traceability_index_v4", "g7_traceability_index_v5",
        "g7_traceability_index_v6", "g7_traceability_index_v7",
    }
    is_v3 = index.get("schema_version") in {
        "g7_traceability_index_v3", "g7_traceability_index_v4",
        "g7_traceability_index_v5", "g7_traceability_index_v6",
        "g7_traceability_index_v7",
    }
    is_v4 = index.get("schema_version") in {
        "g7_traceability_index_v4", "g7_traceability_index_v5",
        "g7_traceability_index_v6", "g7_traceability_index_v7",
    }
    is_v5 = index.get("schema_version") in {
        "g7_traceability_index_v5", "g7_traceability_index_v6",
        "g7_traceability_index_v7",
    }
    is_v6 = index.get("schema_version") in {
        "g7_traceability_index_v6", "g7_traceability_index_v7",
    }
    is_v7 = index.get("schema_version") == "g7_traceability_index_v7"
    out_schema = (
        TRACEABILITY_V7_SCHEMA_VERSION if is_v7
        else (TRACEABILITY_V6_SCHEMA_VERSION if is_v6
              else (TRACEABILITY_V5_SCHEMA_VERSION if is_v5
                    else (TRACEABILITY_V4_SCHEMA_VERSION if is_v4
                          else (TRACEABILITY_V3_SCHEMA_VERSION if is_v3
                                else (TRACEABILITY_V2_SCHEMA_VERSION if is_v2
                                      else TRACEABILITY_SCHEMA_VERSION)))))
    )

    items: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    documented_mismatches: list[dict[str, Any]] = []
    documented_undocumented: list[str] = []
    legacy_undocumented: list[str] = []
    legacy_mismatches: list[str] = []
    legacy_missing: list[str] = []
    docs_text: dict[str, str] = {}

    def _doc_text(rel: str) -> str | None:
        if rel not in docs_text:
            p = root_p / rel
            docs_text[rel] = (
                p.read_text(encoding="utf-8", errors="replace")
                if p.exists() else None
            )
        return docs_text[rel]

    entries = list(index.get("artifacts", [])) + list(
        index.get("canonical_artifacts", [])
    )
    seen_paths: set[str] = set()
    for entry in entries:
        rel = str(entry["path"]).replace("\\", "/")
        if rel in seen_paths:
            continue
        seen_paths.add(rel)
        expected = str(entry.get("sha256"))
        p = root_p / rel
        actual = _sha256_file(p)
        is_legacy = bool(entry.get("legacy")) or bool(entry.get("frozen"))
        item = {
            "path": rel,
            "role": entry.get("role") or entry.get("kind") or "artifact",
            "legacy": is_legacy,
            "legacy_category": entry.get("legacy_category"),
            "expected_sha256": expected,
            "actual_sha256": actual,
            "bytes_expected": entry.get("bytes"),
            "bytes_actual": int(p.stat().st_size) if p.exists() else None,
            "exists": p.exists(),
            "match": bool(actual is not None and actual == expected),
            "documented_in": list(entry.get("documented_in") or []),
        }
        if not p.exists():
            missing.append({"path": rel, "kind": item["role"]})
            if is_legacy:
                legacy_missing.append(rel)
        elif actual != expected:
            mismatches.append({
                "path": rel, "expected_sha256": expected,
                "actual_sha256": actual,
            })
            if is_legacy:
                legacy_mismatches.append(rel)
        docs_refs = list(entry.get("documented_in") or [])
        if docs_refs:
            prefix = expected[:8]
            doc_hits = []
            for doc_rel in docs_refs:
                text = _doc_text(doc_rel)
                present = bool(text is not None and prefix in text)
                doc_hits.append({"doc": doc_rel, "prefix_present": present})
                if not present:
                    documented_mismatches.append({
                        "path": rel, "doc": doc_rel,
                        "sha256_prefix": prefix,
                        "reason": "doc nao contem mais o prefixo do hash",
                    })
            item["documented_checks"] = doc_hits
        else:
            if is_legacy:
                legacy_undocumented.append(rel)
            else:
                documented_undocumented.append(rel)
        items.append(item)

    required_docs: list[dict[str, Any]] = []
    for doc_entry in index.get("required_documents", []):
        rel = str(doc_entry["path"]).replace("\\", "/")
        p = root_p / rel
        ok = p.exists() and p.is_file()
        required_docs.append({
            "path": rel,
            "kind": doc_entry.get("kind", "document"),
            "exists": bool(ok),
        })
        if not ok:
            missing.append({"path": rel, "kind": doc_entry.get("kind", "document")})

    model_cards: list[dict[str, Any]] = []
    for card_entry in index.get("model_cards", []):
        rel = (str(card_entry["path"]).replace("\\", "/")
               if isinstance(card_entry, dict) else str(card_entry).replace("\\", "/"))
        p = root_p / rel
        card_report: dict[str, Any] = {
            "path": rel, "exists": p.exists(), "sha256": _sha256_file(p),
            "changelog_present": False, "changelog_entries": 0,
        }
        if not p.exists():
            missing.append({"path": rel, "kind": "model_card"})
        else:
            try:
                card = json.loads(p.read_text(encoding="utf-8"))
                changelog = card.get("changelog")
                n_entries = (
                    len(changelog) if isinstance(changelog, (list, dict))
                    else (1 if changelog else 0)
                )
                card_report["changelog_present"] = bool(n_entries > 0)
                card_report["changelog_entries"] = int(n_entries)
                if n_entries <= 0:
                    documented_mismatches.append({
                        "path": rel, "doc": None,
                        "reason": "model card sem changelog",
                    })
            except Exception as exc:  # noqa: BLE001
                card_report["error"] = f"{type(exc).__name__}: {exc}"
                documented_mismatches.append({
                    "path": rel, "doc": None,
                    "reason": f"model card invalido: {exc}",
                })
        model_cards.append(card_report)

    excluded = {
        str(x).replace("\\", "/") for x in index.get("excluded", [])
    }
    indexed = set(seen_paths)
    unindexed: list[str] = []
    for pattern in ("data/reference/validation/*.json", "data/manifests/*.json"):
        for p in sorted(root_p.glob(pattern)):
            rel = p.relative_to(root_p).as_posix()
            if rel in indexed or rel in excluded:
                continue
            if pattern.startswith("data/reference") and rel.endswith(
                "g7_traceability_v1.json"
            ):
                continue
            unindexed.append(rel)
    if unindexed:
        documented_mismatches.append({
            "path": None, "doc": None,
            "reason": f"{len(unindexed)} JSONs nao indexados",
        })

    if check_git:
        git_state = _git_state(root_p)
    else:
        git_state = {
            "checked": False, "available": None,
            "status_porcelain_data": [], "tracked_modified": [],
            "diff_names": [], "untracked_new_files": [],
            "untracked_count": 0,
            "historical_artifacts_altered": False,
            "note": "checagem git desativada neste contexto",
        }

    divergences = {
        "missing": missing,
        "hash_mismatches": mismatches,
        "documented_or_card_mismatches": documented_mismatches,
        "unindexed_files": unindexed,
        "historical_artifacts_altered": bool(
            git_state.get("historical_artifacts_altered")
        ),
    }
    has_divergence = bool(
        missing or mismatches or documented_mismatches or unindexed
        or git_state.get("historical_artifacts_altered")
    )
    status = "divergente" if has_divergence else "ok"
    n_legacy_checked = int(sum(1 for i in items if i.get("legacy")))
    has_legacy_divergence = bool(legacy_mismatches or legacy_missing)
    return {
        "schema_version": out_schema,
        "date": date,
        "ticket": (
            "G7/D-T41 (Passo 21)" if not is_v2
            else ("G7/D-T44/D-T82 (Passo 63)" if is_v7
                  else ("G7/D-T44/D-T74 (Passo 54)" if is_v6
                        else ("G7/D-T44/D-T67 (Passo 46)" if is_v5
                              else ("G7/D-T44/D-T59 (Passo 37)" if is_v4
                                    else ("G7/D-T44/D-T51 (Passo 29)" if is_v3
                                          else "G7/D-T44 (Passo 22)")))))
        ),
        "status": status,
        "g7_status": "parcial",
        "partial_note": "G7 permanece parcial: rastreabilidade dos artefatos "
                        "verificada, mas promocao justificada so com G2 final; "
                        "nao alegar G7 completo",
        "index": {
            "path": index_p.as_posix(),
            "sha256": _sha256_file(index_p),
            "schema_version": index.get("schema_version"),
            "n_artifacts_indexed": len(index.get("artifacts", [])),
            "n_canonical_indexed": len(index.get("canonical_artifacts", [])),
            "n_legacy_indexed": int(index.get(
                "n_legacy_artifacts",
                sum(1 for a in index.get("artifacts", []) if a.get("legacy")),
            )),
        },
        "legacy_policy": index.get("legacy_policy") or (
            "v1: artefatos sem mencao em docs sao inventariados como undocumented "
            "(informativo)"
        ),
        "n_files_checked": len(items),
        "n_legacy_checked": n_legacy_checked,
        "n_documents_checked": len(required_docs),
        "n_model_cards_checked": len(model_cards),
        "checks": {
            "hashes_match": len(mismatches) == 0 and len(missing) == 0,
            "legacy_hashes_match": not has_legacy_divergence,
            "documented_hashes_match": len(documented_mismatches) == 0,
            "required_documents_exist": all(d["exists"] for d in required_docs),
            "model_cards_changelog_present": all(
                c.get("changelog_present") for c in model_cards
            ),
            "no_unindexed_json": len(unindexed) == 0,
            "no_historical_artifact_altered": not bool(
                git_state.get("historical_artifacts_altered")
            ),
            "git_checked": bool(git_state.get("checked")),
        },
        "divergences": divergences,
        "items": items,
        "required_documents": required_docs,
        "model_cards": model_cards,
        "undocumented_artifacts": documented_undocumented,
        "legacy_undocumented_count": int(len(legacy_undocumented)),
        "legacy_undocumented": legacy_undocumented,
        "legacy_divergences": {
            "mismatches": legacy_mismatches,
            "missing": legacy_missing,
        },
        "unindexed_files": unindexed,
        "excluded": sorted(excluded),
        "git_state": git_state,
        "note": "Auditoria read-only D-T41/D-T44: nenhum artefato historico e "
                "alterado para passar; novos arquivos nao rastreados em data/ "
                "sao evidencia nova, nao modificacao historica; legado congelado "
                "e conferido por hash sem exigir mencao em docs.",
    }


__all__ = [
    "TRACEABILITY_SCHEMA_VERSION",
    "TRACEABILITY_V2_SCHEMA_VERSION",
    "TRACEABILITY_V3_SCHEMA_VERSION",
    "TRACEABILITY_V4_SCHEMA_VERSION",
    "TRACEABILITY_V5_SCHEMA_VERSION",
    "TRACEABILITY_V6_SCHEMA_VERSION",
    "TRACEABILITY_V7_SCHEMA_VERSION",
    "audit_g7_traceability",
]
