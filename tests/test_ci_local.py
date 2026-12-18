import ast
import copy
import hashlib
import importlib.util
from pathlib import Path

import pytest

from biomass_model.ci_policy import (
    FORBIDDEN_COMMAND_TOKENS,
    build_ci_plan,
    validate_ci_plan,
    validate_junit_target,
)

ROOT = Path(__file__).resolve().parents[1]


def _load_ci_local():
    spec = importlib.util.spec_from_file_location(
        "ci_local_test_module", ROOT / "tools" / "ci_local.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_ci_plan_is_read_only_with_junit_fallback_without_gha():
    # D-T61b: sem workflow GHA versionado; runner local e o plano sao a politica
    plan = build_ci_plan()
    validate_ci_plan(plan)
    names = [s["name"] for s in plan]
    assert names[0] == "lint_ast"
    assert "pytest_junit" in names
    assert "process_guards" in names
    assert any(s["produces_junit"] for s in plan)
    for stage in plan:
        assert stage["writes_reference"] is False
        assert stage["network"] is False
        assert stage["git_push"] is False
        assert all(w.startswith("data/processed/") for w in stage["writes"])
    junit_stage = next(s for s in plan if s["name"] == "pytest_junit")
    assert junit_stage["junit_target"] == "data/processed/junit_ci_local.xml"
    assert "--junitxml=data/processed/junit_ci_local.xml" in junit_stage["command"]
    # verificadores obrigatorios estao no plano
    joined = " ".join(s["command"] for s in plan)
    for token in (
        "check_environment_lock.py",
        "build_master_index.py --verify",
        "build_runbook.py --verify",
        "audit_g7_traceability.py --check-only",
    ):
        assert token in joined


def test_ci_plan_fixture_rejects_write_reference_push_network_and_missing_junit():
    base = build_ci_plan()
    mutated = copy.deepcopy(base)
    mutated[1]["writes_reference"] = True
    with pytest.raises(ValueError, match="data/reference"):
        validate_ci_plan(mutated)
    mutated = copy.deepcopy(base)
    mutated[1]["git_push"] = True
    with pytest.raises(ValueError, match="git push"):
        validate_ci_plan(mutated)
    mutated = copy.deepcopy(base)
    mutated[1]["network"] = True
    with pytest.raises(ValueError, match="rede"):
        validate_ci_plan(mutated)
    mutated = copy.deepcopy(base)
    mutated[1]["command"] = "git push origin main"
    with pytest.raises(ValueError, match="token proibido"):
        validate_ci_plan(mutated)
    mutated = copy.deepcopy(base)
    mutated[1]["writes"] = ["data/reference/validation/novo.json"]
    with pytest.raises(ValueError, match="fora de data/processed"):
        validate_ci_plan(mutated)
    no_junit = [s for s in copy.deepcopy(base) if not s["produces_junit"]]
    with pytest.raises(ValueError, match="sem etapa geradora de junit"):
        validate_ci_plan(no_junit)


def test_ci_runner_sources_have_no_network_imports_and_junit_target_guard(tmp_path):
    forbidden_modules = {"requests", "urllib", "socket", "http", "httpx", "aiohttp"}
    for rel in ("tools/ci_local.py", "src/biomass_model/ci_policy.py"):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        assert not (imported & forbidden_modules), rel
    assert validate_junit_target(
        "data/processed/junit_ci_fixture.xml", root=tmp_path
    ) == "data/processed/junit_ci_fixture.xml"
    with pytest.raises(ValueError, match="data/processed"):
        validate_junit_target("data/reference/validation/junit.xml", root=tmp_path)
    with pytest.raises(ValueError, match=r"\.xml"):
        validate_junit_target("data/processed/junit.txt", root=tmp_path)


def test_ci_runner_fixture_generates_junit_and_fails_closed(tmp_path):
    module = _load_ci_local()
    (tmp_path / "data" / "processed").mkdir(parents=True)
    (tmp_path / "test_ok_fixture.py").write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8",
    )
    out = module.run_pytest_stage(
        tmp_path, "data/processed/junit_ci_fixture.xml"
    )
    assert out["status"] == "ok"
    assert out["junit_exists"] is True
    target = tmp_path / "data" / "processed" / "junit_ci_fixture.xml"
    assert target.exists()
    content = target.read_text(encoding="utf-8")
    assert "<testsuite" in content
    assert out["junit_sha256"] == hashlib.sha256(target.read_bytes()).hexdigest()
    # fixture com falha -> runner fail-closed (status failed) e junit existe
    (tmp_path / "test_ok_fixture.py").write_text(
        "def test_bad():\n    assert False\n", encoding="utf-8",
    )
    out_bad = module.run_pytest_stage(
        tmp_path, "data/processed/junit_ci_fixture_fail.xml"
    )
    assert out_bad["status"] == "failed"
    assert out_bad["returncode"] != 0
    assert out_bad["junit_exists"] is True
    # lint AST nao reformata e detecta erro de sintaxe
    lint_ok = module.run_lint_ast(tmp_path)
    assert lint_ok["status"] == "ok"
    assert lint_ok["reformatted_files"] is False
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "broken.py").write_text("def x(:\n", encoding="utf-8")
    lint_bad = module.run_lint_ast(tmp_path)
    assert lint_bad["status"] == "failed"
    assert lint_bad["errors"]
