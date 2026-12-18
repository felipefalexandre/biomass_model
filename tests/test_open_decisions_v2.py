import copy
import hashlib
import json
from pathlib import Path

from biomass_model.decision_triage import validate_open_decisions_v2

ROOT = Path(__file__).resolve().parents[1]


def _current():
    return json.loads(
        (ROOT / "data/reference/validation/open_decisions_v2.json")
        .read_text(encoding="utf-8")
    )


def test_open_decisions_v2_triage_current_is_valid_and_reduces_pending():
    report = _current()
    assert report["schema_version"] == "open_decisions_v2"
    assert validate_open_decisions_v2(report, ROOT) == []
    v1 = ROOT / "data/reference/validation/open_decisions_v1.json"
    assert hashlib.sha256(v1.read_bytes()).hexdigest() == (
        "50ed89b1e48a00536aba448ac734a7d3138b43d47834d62968b12b3a9352b5cc"
    )
    assert report["closed_count"] == 14
    assert report["pending_count"] < report["source_v1"]["n_pending_v1"]
    assert report["d_t17_closed"] is False
    closed = {i["id"] for i in report["items"] if i["status"] == "closed_documented"}
    assert "D-T17" not in closed
    for item in report["items"]:
        if item["status"] == "closed_documented":
            assert item["class"] == "documentary"
            assert item["closed_by"]
            assert len(item["evidence_sha256"]) == 64
            assert item["evidence_path"]
        else:
            assert item["owner"] and item["deadline"] and item["next_step"]
    assert any(i["id"] == "CVE-SCAN" and i["class"] == "external"
               and i["status"] == "pending" for i in report["items"])
    assert any(i["id"] == "D-T7-passo47" and i["status"] == "pending"
               for i in report["items"])


def test_open_decisions_v2_fixture_blocks_non_documental_or_unsupported_close():
    report = _current()
    # fechar classe cientifica (D-T17) -> falha
    bad_class = copy.deepcopy(report)
    item = next(i for i in bad_class["items"] if i["id"] == "D-T17")
    item["status"] = "closed_documented"
    item["closed"] = True
    item["closed_by"] = "x"
    item["evidence_path"] = "docs/138_passo12_ready_v2_r20_r21_r22_canonical.md"
    item["evidence_sha256"] = hashlib.sha256(
        (ROOT / item["evidence_path"]).read_bytes()
    ).hexdigest()
    issues = validate_open_decisions_v2(bad_class, ROOT)
    assert any("classe nao documental fechada" in i and "D-T17" in i
               for i in issues)

    # fechar documental sem evidence_sha256 -> falha
    bad_ev = copy.deepcopy(report)
    item = next(i for i in bad_ev["items"]
                if i["status"] == "closed_documented")
    item["evidence_sha256"] = ""
    issues2 = validate_open_decisions_v2(bad_ev, ROOT)
    assert any("sem evidence_sha256" in i for i in issues2)

    # evidencia adulterada -> falha
    bad_hash = copy.deepcopy(report)
    item = next(i for i in bad_hash["items"]
                if i["status"] == "closed_documented")
    item["evidence_sha256"] = "0" * 64
    issues3 = validate_open_decisions_v2(bad_hash, ROOT)
    assert any("evidence_sha256 divergente" in i for i in issues3)

    # contagem divergente -> falha
    bad_counts = copy.deepcopy(report)
    bad_counts["counts"]["closed_documented"] = 0
    issues4 = validate_open_decisions_v2(bad_counts, ROOT)
    assert any("counts.closed_documented divergente" in i for i in issues4)
