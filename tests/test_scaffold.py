from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.config_loader import get_repo_root, load_risk_rules, load_settings
from src.observability.metrics import QueryTrace
from src.workflow.ledger import ApprovalRequiredError, execute_credit_stub
from src.workflow.risk_gate import evaluate_risk
from src.workflow.state_machine import TicketState


def test_config_and_relative_root() -> None:
    settings = load_settings()
    rules = load_risk_rules()
    assert settings["company"] == "Swiggy"
    assert settings["retrieval_mode"] in {"A", "B", "C", "D"}
    assert rules["company"] == "Swiggy"
    assert (get_repo_root() / "data" / "sources_manifest.csv").exists()


def test_health_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["company"] == "Swiggy"


def test_ledger_stub_refuses_without_valid_approval_token() -> None:
    with pytest.raises(ApprovalRequiredError):
        execute_credit_stub("T-1", 100.0, "agent_1", None, "idem-1")
    with pytest.raises(ApprovalRequiredError):
        execute_credit_stub("T-1", 100.0, "agent_1", "INVALID", "idem-1")


def test_risk_gate_and_state_enum() -> None:
    assert TicketState.RISK_GATE.value == "RISK_GATE"
    decision = evaluate_risk({
        "amount_inr": 100.0,
        "frustration_score": 0.1,
        "retrieval_confidence": 0.9,
        "delivery_event": "item_short_confirmed",
        "claims_last_30d": 0,
    })
    assert decision.route == "AUTO_DRAFT"


def test_observability_timer() -> None:
    trace = QueryTrace(query_id="q-1", retrieval_mode="D")
    with trace.time_stage("bm25"):
        _ = sum(range(100))
    trace.add_usage(1000, 200)
    assert "bm25" in trace.stage_ms
    assert trace.cost_usd > 0.0
