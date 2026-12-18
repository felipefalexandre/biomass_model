import hashlib
import json
from pathlib import Path

from biomass_model.audit_g7 import audit_g7_traceability


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _setup_tmp(tmp_path):
    val = tmp_path / "data/reference/validation"
    man = tmp_path / "data/manifests"
    val.mkdir(parents=True)
    man.mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "ADR").mkdir()
    (tmp_path / "ADR/README.md").write_text("# ADR\n", encoding="utf-8")
    a = val / "a_v1.json"
    a.write_text(json.dumps({"a": 1}), encoding="utf-8")
    m = man / "m_v1.json"
    m.write_text(json.dumps({"m": 1}), encoding="utf-8")
    card = val / "card_v1.json"
    card.write_text(json.dumps({
        "schema_version": "model_card_v1",
        "changelog": [{"version": 1, "note": "inicial"}],
    }), encoding="utf-8")
    sha_a = _sha(a)
    doc = tmp_path / "docs/999_teste.md"
    doc.write_text(f"Evidencia: `{sha_a[:8]}…`\n", encoding="utf-8")

    def _index(overrides=None, doc_refs=None):
        overrides = overrides or {}
        index = {
            "schema_version": "g7_traceability_index_v1",
            "date": "2026-12-18",
            "artifacts": [
                {
                    "path": "data/reference/validation/a_v1.json",
                    "sha256": overrides.get(
                        "a", sha_a
                    ),
                    "bytes": a.stat().st_size,
                    "documented_in": (doc_refs if doc_refs is not None
                                      else ["docs/999_teste.md"]),
                },
                {
                    "path": "data/manifests/m_v1.json",
                    "sha256": overrides.get("m", _sha(m)),
                    "bytes": m.stat().st_size,
                    "documented_in": [],
                },
                {
                    "path": "data/reference/validation/card_v1.json",
                    "sha256": overrides.get("card", _sha(card)),
                    "bytes": card.stat().st_size,
                    "documented_in": [],
                },
            ],
            "canonical_artifacts": [],
            "required_documents": [
                {"path": "ADR/README.md", "kind": "adr_readme"},
            ],
            "model_cards": [
                {"path": "data/reference/validation/card_v1.json"},
            ],
            "excluded": [
                "data/reference/validation/g7_traceability_index_v1.json",
                "data/reference/validation/g7_traceability_v1.json",
            ],
        }
        index_path = val / "g7_traceability_index_v1.json"
        index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
        return index_path

    return {"root": tmp_path, "a": a, "m": m, "card": card,
            "doc": doc, "index": _index, "sha_a": sha_a}


def test_g7_audit_intact_index_is_ok_and_read_only(tmp_path):
    env = _setup_tmp(tmp_path)
    index_path = env["index"]()
    before = {p: _sha(p) for p in (env["a"], env["m"], env["card"], env["doc"])}
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    after = {p: _sha(p) for p in (env["a"], env["m"], env["card"], env["doc"])}
    assert before == after
    assert report["schema_version"] == "g7_traceability_v1"
    assert report["status"] == "ok"
    assert report["g7_status"] == "parcial"
    assert report["index"]["sha256"] == _sha(index_path)
    assert report["n_files_checked"] == 3
    assert report["n_documents_checked"] == 1
    assert report["n_model_cards_checked"] == 1
    assert report["checks"]["hashes_match"] is True
    assert report["checks"]["documented_hashes_match"] is True
    assert report["checks"]["required_documents_exist"] is True
    assert report["checks"]["model_cards_changelog_present"] is True
    assert report["checks"]["no_unindexed_json"] is True
    assert report["checks"]["no_historical_artifact_altered"] is True
    assert report["git_state"]["checked"] is False
    assert report["undocumented_artifacts"] == [
        "data/manifests/m_v1.json",
        "data/reference/validation/card_v1.json",
    ]
    assert report["divergences"]["hash_mismatches"] == []
    assert report["model_cards"][0]["changelog_present"] is True
    assert report["model_cards"][0]["changelog_entries"] == 1
    assert report["partial_note"].startswith("G7 permanece parcial")


def test_g7_audit_detects_tampered_artifact_index_doc_card_and_unindexed(tmp_path):
    env = _setup_tmp(tmp_path)
    index_path = env["index"]()
    # 1) artefato adulterado -> divergente
    original = env["a"].read_bytes()
    env["a"].write_text(json.dumps({"a": 2}), encoding="utf-8")
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["status"] == "divergente"
    assert report["checks"]["hashes_match"] is False
    assert any(m["path"] == "data/reference/validation/a_v1.json"
               for m in report["divergences"]["hash_mismatches"])
    env["a"].write_bytes(original)

    # 2) hash do indice adulterado -> divergente
    index_path = env["index"](overrides={"m": "0" * 64})
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["status"] == "divergente"
    assert any(m["path"] == "data/manifests/m_v1.json"
               for m in report["divergences"]["hash_mismatches"])
    index_path = env["index"]()

    # 3) doc sem o prefixo do hash -> divergente (documented mismatch)
    doc_text = env["doc"].read_text(encoding="utf-8")
    env["doc"].write_text("sem hash\n", encoding="utf-8")
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["status"] == "divergente"
    assert report["checks"]["documented_hashes_match"] is False
    assert any(m["doc"] == "docs/999_teste.md"
               for m in report["divergences"]["documented_or_card_mismatches"])
    env["doc"].write_text(doc_text, encoding="utf-8")

    # 4) model card sem changelog -> divergente
    card_original = env["card"].read_bytes()
    env["card"].write_text(json.dumps({
        "schema_version": "model_card_v1", "changelog": [],
    }), encoding="utf-8")
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["status"] == "divergente"
    assert report["checks"]["model_cards_changelog_present"] is False
    env["card"].write_bytes(card_original)

    # 5) JSON nao indexado -> divergente
    extra = tmp_path / "data/reference/validation/extra_v1.json"
    extra.write_text("{}", encoding="utf-8")
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["status"] == "divergente"
    assert report["checks"]["no_unindexed_json"] is False
    assert "data/reference/validation/extra_v1.json" in report["unindexed_files"]
    extra.unlink()

    # 6) documento obrigatorio ausente -> divergente
    (tmp_path / "ADR/README.md").unlink()
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["status"] == "divergente"
    assert report["checks"]["required_documents_exist"] is False
    assert any(m["path"] == "ADR/README.md"
               for m in report["divergences"]["missing"])

def test_g7_audit_v2_legacy_and_excluded_self_is_ok_and_tamper_diverges(tmp_path):
    env = _setup_tmp(tmp_path)
    val = tmp_path / "data/reference/validation"
    (val / "g7_traceability_index_v1.json").write_text("{}", encoding="utf-8")
    (val / "g7_traceability_v1.json").write_text("{}", encoding="utf-8")
    (val / "g7_traceability_v2.json").write_text("{}", encoding="utf-8")
    index = {
        "schema_version": "g7_traceability_index_v2",
        "date": "2026-12-18",
        "excluded": [
            "data/reference/validation/g7_traceability_index_v1.json",
            "data/reference/validation/g7_traceability_index_v2.json",
            "data/reference/validation/g7_traceability_v1.json",
            "data/reference/validation/g7_traceability_v2.json",
        ],
        "legacy_policy": "legado congelado indexado como legacy/frozen",
        "n_legacy_artifacts": 1,
        "artifacts": [
            {
                "path": "data/reference/validation/a_v1.json",
                "sha256": env["sha_a"],
                "documented_in": ["docs/999_teste.md"],
                "legacy": False, "frozen": False, "legacy_category": None,
            },
            {
                "path": "data/reference/validation/card_v1.json",
                "sha256": _sha(env["card"]),
                "documented_in": [],
                "legacy": False, "frozen": False, "legacy_category": None,
            },
            {
                "path": "data/manifests/m_v1.json",
                "sha256": _sha(env["m"]),
                "documented_in": [],
                "legacy": True, "frozen": True,
                "legacy_category": "legacy_manifest_feature_store",
            },
        ],
        "canonical_artifacts": [],
        "required_documents": [{"path": "ADR/README.md", "kind": "adr_readme"}],
        "model_cards": [{"path": "data/reference/validation/card_v1.json"}],
    }
    index_path = val / "g7_traceability_index_v2.json"
    index_path.write_text(json.dumps(index), encoding="utf-8")
    m_original = env["m"].read_bytes()
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["schema_version"] == "g7_traceability_v2"
    assert report["status"] == "ok"
    assert report["n_legacy_checked"] == 1
    assert report["checks"]["legacy_hashes_match"] is True
    assert report["checks"]["hashes_match"] is True
    assert report["checks"]["no_unindexed_json"] is True
    assert report["legacy_undocumented_count"] == 1
    assert report["legacy_undocumented"] == ["data/manifests/m_v1.json"]
    assert report["undocumented_artifacts"] == [
        "data/reference/validation/card_v1.json"
    ]
    assert report["divergences"]["unindexed_files"] == []
    assert "data/reference/validation/g7_traceability_v2.json" in report["excluded"]
    assert report["checks"]["model_cards_changelog_present"] is True
    assert _sha(env["m"]) == _sha(env["m"])

    # arquivo legado alterado -> divergente (legacy_hashes_match=false)
    env["m"].write_text(json.dumps({"m": 2}), encoding="utf-8")
    report_legacy = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report_legacy["status"] == "divergente"
    assert report_legacy["checks"]["legacy_hashes_match"] is False
    assert report_legacy["legacy_divergences"]["mismatches"] == [
        "data/manifests/m_v1.json"
    ]
    env["m"].write_bytes(m_original)

    # arquivo normal alterado -> divergente
    env["a"].write_text(json.dumps({"a": 2}), encoding="utf-8")
    report_normal = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report_normal["status"] == "divergente"
    assert report_normal["checks"]["hashes_match"] is False
    assert any(m["path"] == "data/reference/validation/a_v1.json"
               for m in report_normal["divergences"]["hash_mismatches"])

def test_g7_audit_v3_schema_and_excluded_self_is_ok(tmp_path):
    env = _setup_tmp(tmp_path)
    val = tmp_path / "data/reference/validation"
    for name in (
        "g7_traceability_index_v1.json", "g7_traceability_index_v2.json",
        "g7_traceability_v1.json", "g7_traceability_v2.json",
        "g7_traceability_v3.json",
    ):
        (val / name).write_text("{}", encoding="utf-8")
    excluded = [
        "data/reference/validation/g7_traceability_index_v1.json",
        "data/reference/validation/g7_traceability_index_v2.json",
        "data/reference/validation/g7_traceability_index_v3.json",
        "data/reference/validation/g7_traceability_v1.json",
        "data/reference/validation/g7_traceability_v2.json",
        "data/reference/validation/g7_traceability_v3.json",
    ]
    index = {
        "schema_version": "g7_traceability_index_v3",
        "date": "2026-12-18",
        "excluded": excluded,
        "legacy_policy": "legado congelado",
        "n_legacy_artifacts": 1,
        "artifacts": [
            {"path": "data/reference/validation/a_v1.json",
             "sha256": env["sha_a"], "documented_in": ["docs/999_teste.md"],
             "legacy": False, "frozen": False, "legacy_category": None},
            {"path": "data/reference/validation/card_v1.json",
             "sha256": _sha(env["card"]), "documented_in": [],
             "legacy": False, "frozen": False, "legacy_category": None},
            {"path": "data/manifests/m_v1.json", "sha256": _sha(env["m"]),
             "documented_in": [], "legacy": True, "frozen": True,
             "legacy_category": "legacy_manifest_feature_store"},
        ],
        "canonical_artifacts": [
            {"role": "environment_lock_v1",
             "path": "data/reference/environment_lock_v1.json",
             "sha256": "a" * 64, "documented_in": [], "legacy": False,
             "frozen": False, "legacy_category": None},
        ],
        "required_documents": [{"path": "ADR/README.md", "kind": "adr_readme"}],
        "model_cards": [{"path": "data/reference/validation/card_v1.json"}],
    }
    # environment_lock canonico precisa existir para o auditor v3
    lock = tmp_path / "data/reference/environment_lock_v1.json"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"schema_version": "environment_lock_v1"}),
                    encoding="utf-8")
    index["canonical_artifacts"][0]["sha256"] = _sha(lock)
    index_path = val / "g7_traceability_index_v3.json"
    index_path.write_text(json.dumps(index), encoding="utf-8")
    report = audit_g7_traceability(index_path, root=tmp_path, check_git=False)
    assert report["schema_version"] == "g7_traceability_v3"
    assert report["status"] == "ok"
    assert report["g7_status"] == "parcial"
    assert report["checks"]["no_unindexed_json"] is True
    assert report["divergences"]["unindexed_files"] == []
    assert report["legacy_undocumented_count"] == 1
    assert report["checks"]["legacy_hashes_match"] is True
