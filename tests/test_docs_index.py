import re
from pathlib import Path

from biomass_model.docs_index import (
    discover_docs,
    generate_docs_index_markdown,
    validate_docs_index,
)

ROOT = Path(__file__).resolve().parents[1]


def test_docs_index_current_covers_all_docs_and_cited_numbers_exist():
    docs_dir = ROOT / "docs"
    text = (docs_dir / "169_docs_index_consolidation.md").read_text(encoding="utf-8")
    assert validate_docs_index(text, docs_dir) == []
    docs = discover_docs(docs_dir)
    numbers = {d["number"] for d in docs}
    for required in (166, 167, 168, 169, 170, 171, 172, 173, 174):
        assert required in numbers
    # README de entrada aponta para o indice, runbook, artefatos e verificadores
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    lowered = readme.lower()
    assert "docs/169_docs_index_consolidation.md" in readme
    assert "0 champion" in lowered
    assert "não é produto mrv" in lowered or "nao e produto mrv" in lowered
    assert "operational_runbook_v1.json" in readme
    assert "data/reference/validation/" in readme
    assert "tools/ci_local.py" in readme
    assert "tools/build_master_index.py --verify" in readme
    # todo numero de doc citado no README existe
    readme_cited = {int(m.group(1)) for m in re.finditer(r"docs/(\d+)", readme)}
    assert readme_cited <= numbers


def test_docs_index_fixture_missing_doc_and_cited_nonexistent_fail(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "00_um.md").write_text("# Um\nR-01 G0\n", encoding="utf-8")
    (docs / "01_dois.md").write_text("# Dois\nR-06\n", encoding="utf-8")
    (docs / "169_docs_index_consolidation.md").write_text(
        "# Índice\n", encoding="utf-8"
    )
    markdown = generate_docs_index_markdown(tmp_path, date="2026-12-18")
    assert validate_docs_index(markdown, docs) == []
    # remover a linha do doc 01 -> falha
    broken = "\n".join(
        line for line in markdown.splitlines()
        if not line.startswith("| 1 |")
    )
    issues = validate_docs_index(broken, docs)
    assert any("01_dois.md" in issue and "ausente do indice" in issue
               for issue in issues)
    # citar docs/99 inexistente -> falha
    cited = markdown + "\nver docs/99_inexistente.md\n"
    issues2 = validate_docs_index(cited, docs)
    assert any("docs/99" in issue for issue in issues2)
    # linha de indice apontando arquivo inexistente -> falha
    fake_row = "\n| 2 | [02_tres.md](02_tres.md) | Tres | geral | — |"
    issues3 = validate_docs_index(markdown + fake_row, docs)
    assert any("02_tres.md" in issue and "inexistente" in issue
               for issue in issues3)
