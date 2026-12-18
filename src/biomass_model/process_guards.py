"""Guardas de processo automatizadas (D-T55, Passo 33).

Verificacoes de regressao das rotinas manuais do projeto:
(a) unicidade de IDs D-T e secoes §10-§19 em docs/135;
(b) baseline de testes consistente entre docs/130 e o junit mais recente;
(c) cobertura do indice G7 para todo JSON em data/reference/ e data/manifests/;
(d) hashes sha256 completos citados em docs/140+ conferem com os arquivos.
"""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

_HEX64 = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{64}(?![0-9a-fA-F])")
_SECTION = re.compile(r"^##\s+(\d+)\.\s+")
_ID_ROW = re.compile(r"^\|\s*([A-Za-z0-9][A-Za-z0-9-]*)\s*\|")
_DOC_NAME = re.compile(r"^(\d+)_")
_PATH_RE = re.compile(r"data/(?:reference|manifests)/[A-Za-z0-9_./-]+")
_FILE_RE = re.compile(r"([A-Za-z0-9_.-]+\.(?:json|csv))")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_docs135_uniqueness(text: str) -> list[str]:
    issues: list[str] = []
    id_counts: dict[str, int] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        match = _ID_ROW.match(stripped)
        if not match:
            continue
        token = match.group(1)
        if token.startswith("D-T") and len(token) > 3 and token[3].isdigit():
            id_counts[token] = id_counts.get(token, 0) + 1
    for token, count in sorted(id_counts.items()):
        if count > 1:
            issues.append(f"id duplicado em docs/135: {token} aparece {count}x")
    section_counts: dict[int, int] = {}
    for line in text.splitlines():
        match = _SECTION.match(line.strip())
        if match:
            number = int(match.group(1))
            section_counts[number] = section_counts.get(number, 0) + 1
    for number, count in sorted(section_counts.items()):
        if count > 1:
            issues.append(f"secao duplicada em docs/135: §{number} aparece {count}x")
    for required in range(10, 20):
        if section_counts.get(required, 0) != 1:
            issues.append(
                f"secao obrigatoria §{required} em docs/135 com contagem "
                f"{section_counts.get(required, 0)} (esperado 1)"
            )
    return issues


def check_baseline_consistency(docs130_text: str, junit_path: str | Path) -> list[str]:
    issues: list[str] = []
    junit = Path(junit_path)
    try:
        root = ET.parse(junit).getroot()
        suite = root if root.tag == "testsuite" else root.find("testsuite")
        if suite is None:
            return [f"junit sem testsuite: {junit}"]
        expected = {
            "tests": int(suite.attrib.get("tests", 0)),
            "failures": int(suite.attrib.get("failures", 0)),
            "errors": int(suite.attrib.get("errors", 0)),
            "skipped": int(suite.attrib.get("skipped", 0)),
        }
    except Exception as exc:  # noqa: BLE001
        return [f"junit ilegivel {junit}: {exc}"]
    match = re.search(
        r"\*\*(\d+)\s+passed,\s*(\d+)\s+failed,\s*(\d+)\s+errors,\s*"
        r"(\d+)\s+skipped\*\*",
        docs130_text,
    )
    if not match:
        return ["docs/130 sem bloco de baseline '**N passed, ... skipped**'"]
    documented = {
        "tests": int(match.group(1)),
        "failures": int(match.group(2)),
        "errors": int(match.group(3)),
        "skipped": int(match.group(4)),
    }
    for key in ("tests", "failures", "errors", "skipped"):
        if documented[key] != expected[key]:
            issues.append(
                f"baseline divergente em {key}: docs/130={documented[key]} "
                f"vs junit={expected[key]} ({junit.name})"
            )
    if junit.name not in docs130_text:
        issues.append(f"docs/130 nao cita o junit mais recente {junit.name}")
    return issues


def latest_junit_path(root: str | Path) -> Path | None:
    base = Path(root) / "data" / "processed"
    candidates = list(base.glob("junit_*.xml")) if base.exists() else []
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def latest_g7_index_path(root: str | Path) -> Path | None:
    base = Path(root) / "data" / "reference" / "validation"
    candidates = sorted(base.glob("g7_traceability_index_v*.json"))
    if not candidates:
        return None

    def _ver(path: Path) -> int:
        match = re.search(r"_v(\d+)\.json$", path.name)
        return int(match.group(1)) if match else 0

    return max(candidates, key=_ver)


def check_g7_coverage(root: str | Path, index_path: str | Path) -> list[str]:
    root_p = Path(root)
    index_p = Path(index_path)
    if not index_p.is_absolute():
        index_p = root_p / index_p
    data = __import__("json").loads(index_p.read_text(encoding="utf-8"))
    covered: set[str] = set()
    for key in ("artifacts", "canonical_artifacts"):
        for entry in data.get(key, []):
            covered.add(str(entry.get("path")).replace("\\", "/"))
    for item in data.get("excluded", []):
        covered.add(str(item).replace("\\", "/"))
    issues: list[str] = []
    paths: list[Path] = []
    for rel_root in ("data/reference", "data/manifests"):
        base = root_p / rel_root
        if base.exists():
            paths.extend(sorted(base.rglob("*.json")))
    for path in paths:
        rel = path.relative_to(root_p).as_posix()
        if rel not in covered:
            issues.append(f"JSON fora do indice G7 ({index_p.name}): {rel}")
    return issues


def _artifact_index(root: Path) -> dict[str, list[Path]]:
    mapping: dict[str, list[Path]] = {}
    for rel_root in ("data/reference", "data/manifests"):
        base = root / rel_root
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.is_file() and path.suffix.lower() in {".json", ".csv"}:
                mapping.setdefault(path.name, []).append(path)
    return mapping


def check_documented_hashes(
    root: str | Path,
    *,
    docs_dir: str = "docs",
    min_doc_num: int = 140,
) -> list[str]:
    root_p = Path(root)
    docs_path = root_p / docs_dir
    by_name = _artifact_index(root_p)
    cache: dict[Path, str] = {}

    def _hash(path: Path) -> str:
        if path not in cache:
            cache[path] = _sha256(path)
        return cache[path]

    issues: list[str] = []
    if not docs_path.exists():
        return issues
    any_file = re.compile(
        r"[A-Za-z0-9_./-]+\.(?:json|csv|txt|gpkg|zip|xml|shp|dbf|tif|md|py)"
    )

    def _candidates(token: str, explicit_paths: list[str]) -> list[Path]:
        out: list[Path] = []
        for rel in explicit_paths:
            candidate = root_p / rel
            if candidate.exists() and candidate.is_file():
                out.append(candidate)
        name = Path(token).name
        out.extend(by_name.get(name, []))
        unique: list[Path] = []
        seen: set[Path] = set()
        for candidate in out:
            if candidate not in seen:
                seen.add(candidate)
                unique.append(candidate)
        return unique

    def _check_hash(doc_rel: str, line_no: int, digest: str,
                    candidates: list[Path]) -> None:
        if not candidates:
            return
        if not any(_hash(candidate) == digest for candidate in candidates):
            rels = ", ".join(c.relative_to(root_p).as_posix() for c in candidates)
            issues.append(
                f"hash {digest[:8]}… em {doc_rel}:{line_no} nao confere com {rels}"
            )

    for doc in sorted(docs_path.glob("*.md")):
        match = _DOC_NAME.match(doc.name)
        if not match or int(match.group(1)) < int(min_doc_num):
            continue
        doc_rel = doc.relative_to(root_p).as_posix()
        lines = doc.read_text(encoding="utf-8", errors="replace").splitlines()
        for i, line in enumerate(lines):
            hashes = list(_HEX64.finditer(line))
            if not hashes:
                continue
            if line.strip().startswith("|"):
                # linha de tabela: todos os arquivos da linha sao candidatos
                explicit = _PATH_RE.findall(line)
                tokens = _FILE_RE.findall(line) + any_file.findall(line)
                candidates: list[Path] = []
                seen: set[Path] = set()
                for token in tokens:
                    for candidate in _candidates(token, explicit):
                        if candidate not in seen:
                            seen.add(candidate)
                            candidates.append(candidate)
                for hex_match in hashes:
                    _check_hash(doc_rel, i + 1, hex_match.group(0), candidates)
                continue
            for hex_match in hashes:
                start = hex_match.start()
                before = any_file.findall(line[:start])
                after = any_file.findall(line[hex_match.end():])
                token = before[-1] if before else (after[0] if after else None)
                if token is None:
                    continue
                explicit = _PATH_RE.findall(line)
                candidates = _candidates(token, explicit)
                _check_hash(doc_rel, i + 1, hex_match.group(0), candidates)
    return issues


__all__ = [
    "check_baseline_consistency",
    "check_docs135_uniqueness",
    "check_documented_hashes",
    "check_g7_coverage",
    "latest_g7_index_path",
    "latest_junit_path",
]
