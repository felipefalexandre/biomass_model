import hashlib
import json
from pathlib import Path

import pytest

from biomass_model.rebuild_drill import (
    assert_rebuild_target,
    compare_rebuilt_file,
    run_rebuild_drill,
)

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_rebuild_drill_tmp_identical_and_preserves_real_artifacts(tmp_path):
    preserved = {
        "ledger_v2": ROOT / "data/reference/validation/r06_block_ledger_v2.json",
        "g2_current": ROOT / "data/reference/validation/g2_acceptance_current_v1.json",
        "registry": ROOT / "data/reference/model_registry/registry.json",
    }
    before = {k: _sha(v) for k, v in preserved.items()}
    report_out = tmp_path / "rebuild_drill_test_report.json"
    report = run_rebuild_drill(
        ROOT, workdir=tmp_path, report_out=report_out, date="2026-12-18",
    )
    assert report["schema_version"] == "rebuild_drill_v1"
    # assessments v3 e master index v3 sao snapshots historicos: fontes
    # ci_local/ci_policy/build_master_index/build_g7/docs169 evoluíram depois;
    # divergencia e registrada com hash_diff e motivo (nunca sobrescrita).
    # Os derivados que nao dependem dessas fontes sao byte-identicos.
    by_id = {a["id"]: a for a in report["artifacts"]}
    for art_id in (
        "open_decisions_v2", "gate_closure_gaps_v1",
        "data_integrity_monitor_v1", "dataset_card_ready_r04_v3_v1",
    ):
        assert by_id[art_id]["status"] == "identical", by_id[art_id]
    for art_id in (
        "g0_assessment_v3", "g1_assessment_v3", "g3_assessment_v3",
        "g4_assessment_v3", "g5_assessment_v3", "g6_assessment_v3",
        "g7_assessment_v3", "master_traceability_index_v3",
    ):
        item = by_id[art_id]
        assert item["status"] in {"identical", "divergent"}
        if item["status"] == "divergent":
            assert item["hash_diff"]["expected"] != item["hash_diff"]["rebuilt"]
            assert "fontes de evidencia evoluíram" in item["reason"]
    assert report["summary"]["n_divergent"] == 8
    assert report["status"] == "divergent"
    assert report["summary"]["n_identical"] == 4
    assert report["summary"]["n_not_available"] == 1
    ready = by_id["ready_r04_v3_csv"]
    assert ready["status"] == "not_available"
    assert "30 CSVs" in ready["reason"]
    assert ready["expected_sha256"].startswith("29ed02f2")
    assert report["versioned_artifacts_unchanged"] is True
    assert all(v["unchanged"] for v in report["preserved"].values())
    assert {k: _sha(v) for k, v in preserved.items()} == before
    assert report["cleanup_done"] is True
    assert report["wrote_data_reference"] is False
    assert list(tmp_path.glob("rebuild_*")) == [report_out]
    saved = json.loads(report_out.read_text(encoding="utf-8"))
    assert saved["status"] == "divergent"
    assert saved["summary"]["n_identical"] == 4


def test_rebuild_drill_divergent_diff_and_forbidden_reference_write(tmp_path):
    expected = ROOT / "data/reference/validation/g0_assessment_v3.json"
    altered = tmp_path / "rebuild_altered.json"
    altered.write_bytes(expected.read_bytes() + b" ")
    compare = compare_rebuilt_file(expected, altered)
    assert compare["status"] == "divergent"
    assert compare["expected_sha256"] != compare["rebuilt_sha256"]
    assert compare["hash_diff"]["expected"] == compare["expected_sha256"]
    with pytest.raises(ValueError, match="fora do rebuild temp"):
        assert_rebuild_target(
            ROOT / "data/reference/validation/rebuild_escape.json",
            tmp_path,
        )
    target = assert_rebuild_target(tmp_path / "rebuild_ok.json", tmp_path)
    assert target == (tmp_path / "rebuild_ok.json").resolve()
