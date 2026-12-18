import hashlib
from pathlib import Path

import pytest

from biomass_model.m1_playbook_drill import (
    REAL_G2,
    REAL_LEDGER_V2,
    assert_drill_target,
    run_m1_playbook_drill,
)

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_m1_drill_end_to_end_fixture_cleans_up_and_keeps_real_data_intact(tmp_path):
    ledger = ROOT / REAL_LEDGER_V2
    g2 = ROOT / REAL_G2
    ledger_before = _sha(ledger)
    g2_before = _sha(g2)
    ref_before = sorted(
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "data" / "reference").rglob("*") if p.is_file()
    )
    summary = run_m1_playbook_drill(ROOT, workdir=tmp_path, date="2026-12-18")
    assert summary["status"] == "ok_fixture_only"
    assert summary["fixture_only"] is True
    assert summary["official_acceptance"] is False
    assert summary["preflight"]["ready_for_intake"] is True
    assert summary["preflight"]["no_ledger_written"] is True
    assert summary["intake"]["status"] == "closed"
    assert summary["intake"]["g2_closed_in_fixture"] is True
    assert summary["intake"]["n_eligible"] == 60
    assert summary["intake"]["loso_n_folds"] == 2
    assert summary["dossier"]["fixture_only"] is True
    assert summary["dossier"]["signed"] is False
    assert summary["dossier"]["acceptance_decision_taken"] is False
    assert summary["r06_fixture_status"] == "fixture_closed_not_official"
    assert summary["real_ledger_v2"]["unchanged"] is True
    assert summary["real_ledger_v2"]["after_sha256"] == ledger_before
    assert summary["real_g2_current"]["unchanged"] is True
    assert summary["real_g2_current"]["g2_closed"] is False
    assert summary["wrote_data_reference"] is False
    assert summary["persisted_outside_fixture"] is False
    assert summary["g2_closed_persisted_outside_fixture"] is False
    assert summary["reference_files_unchanged"] is True
    assert summary["cleanup_done"] is True
    assert _sha(ledger) == ledger_before
    assert _sha(g2) == g2_before
    assert sorted(
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "data" / "reference").rglob("*") if p.is_file()
    ) == ref_before
    # limpeza automatica: nenhum diretorio drill_* permanece
    assert list(tmp_path.glob("drill_*")) == []
    assert summary["drill_files"]
    assert all(f["path"].startswith("drill_") for f in summary["drill_files"])


def test_m1_drill_refuses_writes_outside_temp(tmp_path):
    drill_root = tmp_path / "drill_root"
    drill_root.mkdir()
    with pytest.raises(ValueError, match="fora do drill temp"):
        assert_drill_target(
            ROOT / "data/reference/validation/drill_g2_closed.json", drill_root
        )
    with pytest.raises(ValueError, match="prefixo drill_"):
        assert_drill_target(drill_root / "out.json", drill_root)
    target = assert_drill_target(drill_root / "drill_ok.json", drill_root)
    assert target == (drill_root / "drill_ok.json").resolve()
