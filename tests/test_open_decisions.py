import copy
import json
from pathlib import Path

from biomass_model.open_decisions import (
    OPEN_DECISIONS_SCHEMA_VERSION,
    validate_open_decisions,
)

ROOT = Path(__file__).resolve().parents[1]


def _current():
    return json.loads(
        (ROOT / "data/reference/validation/open_decisions_v1.json")
        .read_text(encoding="utf-8")
    )


def test_open_decisions_current_is_valid_and_lists_tickets_backlog_d17():
    report = _current()
    assert report["schema_version"] == OPEN_DECISIONS_SCHEMA_VERSION
    assert report["no_closure_by_decree"] is True
    assert report["status_changes"] == []
    assert validate_open_decisions(report, ROOT) == []
    tickets = {t["ticket_id"] for t in report["tickets"]}
    assert {
        "G5-JOBLIB-BLOB-NAO-DETERMINISTICO",
        "G6-TABLE-READY-FAIXA",
        "G6-TABLE-READY-DOMINIO",
    } <= tickets
    assert all(t["owner"] and t["next_step"] and t["closed"] is False
               for t in report["tickets"])
    backlog = {i["id"] for i in report["backlog_items"]}
    assert {"R-10", "R-17", "R-18", "R-19"} <= backlog
    r_items = {i["id"] for i in report["r_items_without_owner_deadline"]}
    assert {"R-06", "R-10", "R-17", "R-18", "R-19"} <= r_items
    assert report["d_t17"]["owner"] == "ciencia/modelagem"
    assert report["d_t17"]["status"] == "active"
    for section in ("pending_decisions", "r_items_without_owner_deadline",
                    "tickets", "backlog_items"):
        assert all(item["owner"] and item["next_step"]
                   for item in report[section])


def test_open_decisions_fails_without_owner_or_with_unknown_ticket():
    report = _current()
    broken_owner = copy.deepcopy(report)
    broken_owner["pending_decisions"][0]["owner"] = ""
    issues = validate_open_decisions(broken_owner, ROOT)
    assert any("item sem dono" in issue for issue in issues)
    broken_ticket = copy.deepcopy(report)
    broken_ticket["tickets"].append({
        "ticket_id": "TICKET-INEXISTENTE-999",
        "owner": "QA", "next_step": "fechar", "closed": False,
    })
    issues2 = validate_open_decisions(broken_ticket, ROOT)
    assert any("ticket citado inexistente" in issue for issue in issues2)
    broken_closure = copy.deepcopy(report)
    broken_closure["no_closure_by_decree"] = False
    broken_closure["tickets"][0]["closed"] = True
    issues3 = validate_open_decisions(broken_closure, ROOT)
    assert any("no_closure_by_decree" in issue for issue in issues3)
    assert any("fechado por decreto" in issue for issue in issues3)
