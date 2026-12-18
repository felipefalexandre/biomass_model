import json
from pathlib import Path

from biomass_model.dependency_audit import (
    GUARDED_SOURCES,
    compare_dependencies,
    source_guard_errors,
    validate_dependency_audit,
)

ROOT = Path(__file__).resolve().parents[1]


def test_dependency_audit_current_lock_intact_and_offline():
    report = json.loads(
        (ROOT / "data/reference/validation/dependency_audit_v1.json")
        .read_text(encoding="utf-8")
    )
    assert report["schema_version"] == "dependency_audit_v1"
    assert report["status"] == "ok"
    assert validate_dependency_audit(report, ROOT) == []
    assert report["network_used"] is False
    assert report["installed_or_updated"] is False
    assert report["lock"]["sha256"] == (
        "374e369f69c11455b6055842d689de523d97f5a76c886177bd1cfee931b79a15"
    )
    assert report["lock"]["untouched"] is True
    assert report["counts"]["n_missing_imports"] == 0
    assert report["counts"]["n_runtime_mismatches"] == 0
    assert report["cve_scan_policy"]["executed"] is False
    assert report["cve_scan_policy"]["open_decisions_v2_item"] == "CVE-SCAN"
    assert report["source_guard"]["ok"] is True
    assert report["counts"]["n_imports"] >= 10


def test_dependency_audit_fixture_missing_package_and_mismatch_are_drift():
    lock = {"numpy": "2.0.0", "pandas": "2.0.0"}
    runtime_ok = {"numpy": "2.0.0", "pandas": "2.0.0"}
    dmap = {"numpy": ["numpy"], "pandas": ["pandas"]}
    ok = compare_dependencies(
        ["numpy", "pandas"], lock, distributions_map=dmap,
        runtime_version=lambda d: runtime_ok.get(d),
    )
    assert ok["status"] == "ok"
    assert ok["missing_imports"] == []
    assert ok["runtime_mismatches"] == []
    # pacote importado ausente no runtime -> drift
    runtime_missing = {"numpy": "2.0.0"}
    drift = compare_dependencies(
        ["numpy", "pandas", "pacote_ausente"], lock,
        distributions_map={**dmap, "pacote_ausente": ["pacote-ausente"]},
        runtime_version=lambda d: runtime_missing.get(d),
    )
    assert drift["status"] == "drift"
    assert "pacote_ausente" in drift["missing_imports"]
    assert "pandas" in drift["missing_imports"]
    assert drift["checks"]["all_project_imports_installed"] is False
    # lock divergente do runtime -> drift
    mismatch = compare_dependencies(
        ["numpy", "pandas"], lock, distributions_map=dmap,
        runtime_version=lambda d: {"numpy": "9.9.9", "pandas": "2.0.0"}.get(d),
    )
    assert mismatch["status"] == "drift"
    assert mismatch["checks"]["lock_versions_match_runtime"] is False
    assert any(m["distribution"] == "numpy"
               for m in mismatch["runtime_mismatches"])


def test_dependency_audit_source_guard_rejects_pip_install_and_network(tmp_path):
    assert source_guard_errors(
        [ROOT / rel for rel in GUARDED_SOURCES]
    ) == []
    bad = tmp_path / "bad_tool.py"
    bad.write_text(
        "import subprocess\n"
        "subprocess.run(['pip', 'install', 'x'])\n",
        encoding="utf-8",
    )
    errors = source_guard_errors([bad])
    assert any("import proibido" in e for e in errors)
    assert any("chamada de processo proibida" in e for e in errors)
    bad2 = tmp_path / "bad_tool2.py"
    bad2.write_text("URL = 'https://example.invalid'\n", encoding="utf-8")
    errors2 = source_guard_errors([bad2])
    assert any("token proibido" in e for e in errors2)
