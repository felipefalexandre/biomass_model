"""Indice de navegacao dos documentos (D-T64, Passo 43).

Le ``docs/*.md`` (read-only; nenhum doc e renumerado/alterado) e gera o mapa
de navegacao por tema/R-item/portao. ``validate_docs_index`` garante que todo
documento esta no indice e que todo numero de doc citado existe (guarda
semelhante ao Passo 33).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

DOCS_INDEX_SCHEMA_VERSION = "docs_index_v1"
_DOC_FILE = re.compile(r"^(\d+)_([A-Za-z0-9_.-]+)\.md$")
_TABLE_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*\[([^\]]+)\]\(([^)]+)\)")
_DOC_REF = re.compile(r"docs/(\d+)(?:_[A-Za-z0-9_.-]+)?\.md?")
_R_ID = re.compile(r"\bR-\d+[a-z]?\b")
_G_ID = re.compile(r"\bG[0-7]\b")

THEME_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("CI e automação", ("workflow", "ci_local", "ci/automação", "guardas", "process_guards", "runbook")),
    ("Dataset card e dados", ("dataset card", "dataset_card", "ready_r04", "manifesto", "ingest")),
    ("Coordenadas e pré-validação", ("coordenada", "preflight", "coordinates", "m1")),
    ("Índice mestre e rastreabilidade G7", ("g7", "rastreabilidade", "índice mestre", "indice mestre", "master_")),
    ("Portões e assessments", ("g0", "g1", "g2", "g3", "g4", "g5", "g6", "g7", "portão", "portao", "assessment", "gate")),
    ("R-16 alometria", ("alometr", "r-16", "allometr")),
    ("R-24/R-12 fitofisionomia IBGE", ("fitofisionomia", "ibge", "r-24", "r-12", "produto c", "produto_c")),
    ("R-06/R-13/R-09 validação e incerteza", ("r-06", "r-13", "r-09", "conformal", "incerteza", "validação", "validacao", "aoa")),
    ("SITS/séries temporais", ("sitsbook", "sits", "série temporal", "serie temporal", "fenologia")),
    ("Backlog e exploração", ("backlog", "r-17", "r-18", "r-19", "r-10")),
)


def discover_docs(docs_dir: str | Path) -> list[dict[str, Any]]:
    base = Path(docs_dir)
    found: list[dict[str, Any]] = []
    if not base.exists():
        return found
    for path in sorted(base.glob("*.md")):
        match = _DOC_FILE.match(path.name)
        if not match:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        title = path.stem
        for line in text.splitlines():
            if line.startswith("#"):
                title = line.lstrip("#").strip()
                break
        lowered = (path.name + " " + title + " " + text[:4000]).lower()
        themes = [
            theme for theme, keywords in THEME_RULES
            if any(k in lowered for k in keywords)
        ]
        if not themes:
            themes = ["geral"]
        ids = sorted(
            set(_R_ID.findall(text[:20000])) | set(_G_ID.findall(text[:20000]))
        )
        found.append({
            "number": int(match.group(1)),
            "name": path.name,
            "title": title,
            "themes": themes[:3],
            "ids": ids[:8],
            "bytes": int(path.stat().st_size),
        })
    return found


def generate_docs_index_markdown(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> str:
    root_p = Path(root)
    docs = discover_docs(root_p / "docs")
    lines = [
        "# 169 — Consolidação da navegação dos documentos (D-T64, Passo 43)",
        "",
        f"**Data:** {date} · **Base:** índice mestre e runbook versionados · "
        "**Natureza:** navegação read-only; histórico de docs preservado, "
        "nenhum doc renumerado."
        "",
        "## 1. O que é e o que não é",
        "",
        "- **O que é:** repositório experimental de estimativa de biomassa acima "
        "do solo (AGB) com rastreabilidade de decisões/artefatos e verificadores "
        "read-only.",
        "- **O que não é:** **não é produto MRV**, não tem aceite G2 final, "
        "R-13/R-09 ou `d_t7_acceptance_v1`; **0 champion**; G0/G3/G4/G7 "
        "permanecem parciais e G2 permanece blocked. `ready_r04_v3` é dataset "
        "experimental de treino interno sob gates.",
        "- **Entrada rápida:** `README.md`, `HANDOFF.md`, este índice "
        "(`docs/169_docs_index_consolidation.md`), runbook "
        "`data/reference/validation/operational_runbook_v1.json` e artefatos em "
        "`data/reference/validation/`.",
        "",
        "## 2. Mapa por tema (R-item/portão)",
        "",
    ]
    by_theme: dict[str, list[str]] = {}
    for doc in docs:
        for theme in doc["themes"]:
            by_theme.setdefault(theme, []).append(
                f"[docs/{doc['number']}]({doc['name']})"
            )
    for theme in sorted(by_theme):
        refs = by_theme[theme]
        lines.append(f"- **{theme}** ({len(refs)}): " + ", ".join(refs))
    lines += [
        "",
        "## 3. Índice completo dos documentos",
        "",
        "| Número | Documento | Título | Tema | IDs citados |",
        "|---:|---|---|---|---|",
    ]
    for doc in docs:
        ids = ", ".join(doc["ids"]) if doc["ids"] else "—"
        lines.append(
            f"| {doc['number']} | [{doc['name']}]({doc['name']}) | "
            f"{doc['title']} | {'; '.join(doc['themes'])} | {ids} |"
        )
    lines += [
        "",
        "## 4. Bloqueios M1–M5 e prazos",
        "",
        "- **M1–M3 bloqueados:** sem coordenadas/dados reais pós-2017; "
        "G2 blocked (`g2_acceptance_current_v1.json`), 0 elegível/0–30 por "
        "bioma; Passos 27/31/39/47 bloqueados (nada simulado).",
        "- **M4–M5 não iniciados:** `d_t7_acceptance_v1` só com decisão "
        "assinada do dono (M4); retreino somente após assinatura (M5), sem "
        "promoção automática; promoção exige G2 final + gate R-02.",
        "- **Prazos vigentes:** 2027-01-31 (I22, I20, I19, I23) e 2027-02-10 "
        "(I07, I10, I16, I17, I18, I21).",
        "",
        "## 5. Artefatos e verificadores",
        "",
        "- **Artefatos:** `data/reference/validation/` (índice mestre, runbook, "
        "assessments, diagnósticos, preflight) e `data/reference/dataset_card_"
        "ready_r04_v3_v1.json`.",
        "- **CI (D-T61/D-T61b):** runner local somente leitura `tools/ci_local.py` "
        "(fallback sem GHA; workflow não versionado por falta de escopo `workflow` "
        "no token OAuth; junit em `data/processed/`).",
        "- **Verificadores:** `tools/check_environment_lock.py`, "
        "`tools/build_runbook.py --verify`, `tools/build_master_index.py "
        "--verify`, `tools/audit_g7_traceability.py --check-only`, "
        "`tests/test_process_guards.py`.",
        "- **Reconciliação de `docs/130`:** linhas antigas preservadas; adendo "
        "D-T64 aponta status atualizados (assessments v3, dataset card, "
        "preflight, índice de docs) sem apagar histórico.",
        "- **Runbook:** `python tools/build_runbook.py --verify` antes de "
        "retomar; proibições mantidas (sem `g2_closed=true` sem dado real, sem "
        "retreino sem M4, sem promoção sem G2 final + R-02).",
        "",
        "**Schema:** `" + DOCS_INDEX_SCHEMA_VERSION + "` · **Docs indexados:** "
        + str(len(docs)) + ".",
    ]
    return "\n".join(lines) + "\n"


def validate_docs_index(
    markdown_text: str, docs_dir: str | Path,
) -> list[str]:
    issues: list[str] = []
    base = Path(docs_dir)
    actual_files: set[str] = set()
    actual_numbers: set[int] = set()
    if not base.exists():
        return [f"docs_dir ausente: {base}"]
    for path in base.glob("*.md"):
        match = _DOC_FILE.match(path.name)
        if match:
            actual_files.add(path.name)
            actual_numbers.add(int(match.group(1)))
    listed_files: set[str] = set()
    listed_numbers: set[int] = set()
    for line in markdown_text.splitlines():
        row = _TABLE_ROW.match(line.strip())
        if not row:
            continue
        number = int(row.group(1))
        target = row.group(3).strip()
        listed_numbers.add(number)
        listed_files.add(Path(target).name)
    for name in sorted(actual_files - listed_files):
        issues.append(f"doc ausente do indice: {name}")
    for name in sorted(listed_files - actual_files):
        issues.append(f"doc indexado inexistente: {name}")
    for number, name in (
        (n, sorted(f for f in actual_files if f.startswith(f"{n:02d}_")))
        for n in sorted(listed_numbers)
    ):
        if not name:
            issues.append(f"numero indexado sem doc: {number}")
    cited = {int(m.group(1)) for m in _DOC_REF.finditer(markdown_text)}
    for number in sorted(cited - actual_numbers):
        issues.append(f"numero de doc citado inexistente: docs/{number:02d}")
    return issues


__all__ = [
    "DOCS_INDEX_SCHEMA_VERSION",
    "discover_docs",
    "generate_docs_index_markdown",
    "validate_docs_index",
]
