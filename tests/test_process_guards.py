import hashlib
import json
from pathlib import Path

from biomass_model.process_guards import (
    check_baseline_consistency,
    check_documented_hashes,
    check_docs135_uniqueness,
    check_g7_coverage,
)

ROOT = Path(__file__).resolve().parents[1]


def test_docs135_ids_and_sections_unique_current_and_fixture(tmp_path):
    text = (ROOT / "docs/135_decisions_p_passo10.md").read_text(encoding="utf-8")
    assert check_docs135_uniqueness(text) == []
    duplicated = text + "\n| D-T55 | duplicado | x | x | x |\n"
    issues = check_docs135_uniqueness(duplicated)
    assert any("D-T55" in issue and "duplicado" in issue for issue in issues)
    missing_section = text.replace("## 12. ", "## 99. ", 1)
    issues2 = check_docs135_uniqueness(missing_section)
    assert any("§12" in issue for issue in issues2)
    duplicated_section = text + "\n## 11. Decisões P do Passo 17 (registradas antes do código)\n"
    issues3 = check_docs135_uniqueness(duplicated_section)
    assert any("§11" in issue and "duplicada" in issue for issue in issues3)


def test_baseline_consistency_matches_latest_junit_and_fixture(tmp_path):
    junit = tmp_path / "junit_fixture.xml"
    junit.write_text(
        '<testsuite name="pytest" tests="5" failures="0" errors="0" skipped="0" />',
        encoding="utf-8",
    )
    good_doc = "**5 passed, 0 failed, 0 errors, 0 skipped** (`junit_fixture.xml`, `sha256=abc…`)."
    assert check_baseline_consistency(good_doc, junit) == []
    bad_doc = "**4 passed, 0 failed, 0 errors, 0 skipped** (`junit_fixture.xml`)."
    issues = check_baseline_consistency(bad_doc, junit)
    assert any("tests" in issue for issue in issues)
    bad_fail = "**5 passed, 1 failed, 0 errors, 0 skipped** (`junit_fixture.xml`)."
    assert any("failures" in issue for issue in check_baseline_consistency(bad_fail, junit))
    missing_name = "**5 passed, 0 failed, 0 errors, 0 skipped** (`junit_other.xml`)."
    assert any("nao cita" in issue for issue in check_baseline_consistency(missing_name, junit))


def test_g7_coverage_current_and_fixture(tmp_path):
    from biomass_model.process_guards import latest_g7_index_path

    index_path = latest_g7_index_path(ROOT)
    assert index_path is not None
    assert check_g7_coverage(ROOT, index_path) == []
    # fixture: index sem o JSON novo -> falha; com legacy/frozen -> passa
    root = tmp_path
    val = root / "data/reference/validation"
    val.mkdir(parents=True)
    (val / "novo_v1.json").write_text("{}", encoding="utf-8")
    index = {
        "schema_version": "g7_traceability_index_v3",
        "artifacts": [],
        "canonical_artifacts": [],
        "excluded": ["data/reference/validation/g7_traceability_index_v9.json"],
    }
    idx = val / "g7_traceability_index_v9.json"
    idx.write_text(json.dumps(index), encoding="utf-8")
    issues = check_g7_coverage(root, idx)
    assert any("novo_v1.json" in issue for issue in issues)
    index["artifacts"] = [{
        "path": "data/reference/validation/novo_v1.json",
        "sha256": "a" * 64, "legacy": True, "frozen": True,
    }]
    idx.write_text(json.dumps(index), encoding="utf-8")
    assert check_g7_coverage(root, idx) == []
    index["artifacts"] = []
    index["excluded"] = [
        "data/reference/validation/g7_traceability_index_v9.json",
        "data/reference/validation/novo_v1.json",
    ]
    idx.write_text(json.dumps(index), encoding="utf-8")
    assert check_g7_coverage(root, idx) == []


def test_documented_hashes_current_and_fixture(tmp_path):
    # guarda atual: todos os hashes de docs/140+ proximos a arquivos conferem
    issues = check_documented_hashes(ROOT)
    assert issues == []
    # fixture: hash correto passa; hash adulterado falha
    root = tmp_path
    art = root / "data/reference/validation/art_v1.json"
    art.parent.mkdir(parents=True)
    art.write_text('{"x":1}', encoding="utf-8")
    good_hash = hashlib.sha256(art.read_bytes()).hexdigest()
    docs = root / "docs"
    docs.mkdir()
    doc = docs / "140_teste.md"
    doc.write_text(f"`art_v1.json` (`{good_hash}`)\n", encoding="utf-8")
    assert check_documented_hashes(root, min_doc_num=140) == []
    bad_hash = "0" * 64
    doc.write_text(f"`art_v1.json` (`{bad_hash}`)\n", encoding="utf-8")
    issues = check_documented_hashes(root, min_doc_num=140)
    assert any("art_v1.json" in issue and "nao confere" in issue for issue in issues)
    # hash sem arquivo proximo e ignorado
    doc.write_text(f"commit {bad_hash}\n", encoding="utf-8")
    assert check_documented_hashes(root, min_doc_num=140) == []
    # docs < 140 ignorados
    doc2 = docs / "139_antigo.md"
    doc2.write_text(f"`art_v1.json` (`{bad_hash}`)\n", encoding="utf-8")
    assert check_documented_hashes(root, min_doc_num=140) == []
