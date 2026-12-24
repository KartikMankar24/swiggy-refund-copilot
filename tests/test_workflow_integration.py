from __future__ import annotations

import json
from src.config_loader import get_repo_root
from src.workflow.state_machine import TicketState, run_triage_workflow


def test_swiggy_clean_micro_refund_wallet_or_source() -> None:
    tickets = [json.loads(l) for l in (get_repo_root() / "data" / "synthetic_tickets.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    clean = next(t for t in tickets if t["slice"] == "clean_missing_item")
    res = run_triage_workflow(clean["ticket_id"], clean["text"], write_audit=False)
    assert res.state == TicketState.AUTO_DRAFT
    assert res.decision.refund_rail in ("SWIGGY_WALLET", "ORIGINAL_SOURCE")


def test_swiggy_serial_claimer_escalates() -> None:
    tickets = [json.loads(l) for l in (get_repo_root() / "data" / "synthetic_tickets.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    sc = next(t for t in tickets if t["slice"] == "serial_claimer")
    res = run_triage_workflow(sc["ticket_id"], sc["text"], write_audit=False)
    assert res.state == TicketState.ESCALATE
    assert "serial_claim_fraud_signal" in res.decision.reasons
