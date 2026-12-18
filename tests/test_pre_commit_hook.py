import json
import subprocess
import sys
from pathlib import Path

from biomass_model.docs_index import generate_docs_index_markdown
from biomass_model.pre_commit_hook import (
    DEFAULT_SUBPROCESS_COMMANDS,
    HOOK_MARKER,
    install_git_hook,
    run_direct_guards,
)

ROOT = Path(__file__).resolve().parents[1]


def _fixture(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir(parents=True)
    (docs / "00_um.md").write_text("# Um\nR-01 G0\n", encoding="utf-8")
    lines = ["# 135 — decisoes", ""]
    for n in range(10, 20):
        lines.append(f"## {n}. Secao {n}")
        lines.append("")
        lines.append("| ID | Decisao | Dono | Prazo | Impacto |")
        lines.append("|---|---|---|---|---|")
        lines.append(f"| D-T{n} | decisao {n} | QA | Adiado | ok |")
        lines.append("")
    (docs / "135_decisions_p_passo10.md").write_text(
        "\n".join(lines), encoding="utf-8",
    )
    (docs / "169_docs_index_consolidation.md").write_text(
        "# 169 — Indice\n", encoding="utf-8",
    )
    generated = generate_docs_index_markdown(tmp_path, date="2026-12-18")
    (docs / "169_docs_index_consolidation.md").write_text(
        generated, encoding="utf-8",
    )
    val = tmp_path / "data" / "reference" / "validation"
    val.mkdir(parents=True)
    art = val / "art_v1.json"
    art.write_text('{"a":1}', encoding="utf-8")
    index = {
        "schema_version": "g7_traceability_index_v9",
        "artifacts": [{
            "path": "data/reference/validation/art_v1.json",
            "sha256": __import__("hashlib").sha256(art.read_bytes()).hexdigest(),
            "legacy": False, "frozen": False,
        }],
        "canonical_artifacts": [],
        "excluded": [
            "data/reference/validation/g7_traceability_index_v9.json",
        ],
    }
    (val / "g7_traceability_index_v9.json").write_text(
        json.dumps(index), encoding="utf-8",
    )
    return tmp_path


def test_pre_commit_hook_fixture_clean_zero_and_unindexed_nonzero(tmp_path):
    root = _fixture(tmp_path)
    direct = run_direct_guards(root)
    assert direct["status"] == "ok", direct
    script = str(ROOT / "tools" / "pre_commit_check.py")
    clean = subprocess.run(
        [sys.executable, script, "--root", str(root), "--direct-only"],
        cwd=root, capture_output=True, text=True, timeout=60,
    )
    assert clean.returncode == 0, clean.stdout + clean.stderr
    payload = json.loads(clean.stdout)
    assert payload["status"] == "ok"
    assert payload["full_suite_executed"] is False
    assert payload["network_used"] is False
    assert payload["writes_reference"] is False
    # artefato novo nao indexado -> exit != 0
    new_file = root / "data" / "reference" / "validation" / "novo_v1.json"
    new_file.write_text("{}", encoding="utf-8")
    dirty = subprocess.run(
        [sys.executable, script, "--root", str(root), "--direct-only"],
        cwd=root, capture_output=True, text=True, timeout=60,
    )
    assert dirty.returncode != 0
    payload_dirty = json.loads(dirty.stdout)
    assert payload_dirty["status"] == "failed"
    assert any("novo_v1.json" in i for c in payload_dirty["checks"]
               for i in c.get("issues", []))
    # remove e volta a passar
    new_file.unlink()
    clean2 = subprocess.run(
        [sys.executable, script, "--root", str(root), "--direct-only"],
        cwd=root, capture_output=True, text=True, timeout=60,
    )
    assert clean2.returncode == 0


def test_pre_commit_hook_install_detects_existing_and_never_overwrites(tmp_path):
    root = tmp_path
    hooks = root / ".git" / "hooks"
    hooks.mkdir(parents=True)
    existing = hooks / "pre-commit"
    existing.write_text("#!/bin/sh\necho user-hook\n", encoding="utf-8")
    before = existing.read_bytes()
    result = install_git_hook(root)
    assert result["status"] == "exists_not_overwritten"
    assert result["overwrote"] is False
    assert existing.read_bytes() == before
    # CLI tambem recusa com exit 2 sem sobrescrever
    script = str(ROOT / "tools" / "pre_commit_check.py")
    cli = subprocess.run(
        [sys.executable, script, "--root", str(root), "--install"],
        capture_output=True, text=True, timeout=60,
    )
    assert cli.returncode == 2
    assert existing.read_bytes() == before
    # quando ausente, instala sem forcar
    existing.unlink()
    installed = install_git_hook(root)
    assert installed["status"] == "installed"
    assert installed["overwrote"] is False
    content = existing.read_text(encoding="utf-8")
    assert HOOK_MARKER in content
    assert "tools/pre_commit_check.py" in content


def test_pre_commit_hook_plan_is_quick_and_not_full_suite():
    names = [name for name, _ in DEFAULT_SUBPROCESS_COMMANDS]
    assert "process_guards" in names
    assert "docs_index_verify" in names
    assert "g7_audit_check_only" in names
    for _, argv in DEFAULT_SUBPROCESS_COMMANDS:
        assert not (argv[:3] == ["-m", "pytest", "-q"])
        assert all(token not in " ".join(argv).lower()
                   for token in ("pip install", "curl", "wget", "http://"))
