"""Swiggy dual-source workflow state machine (Hybrid policy RAG + deterministic order log lookup)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from src.agents.intake import IntakeExtraction, extract_intake
from src.retrieval.pipeline import HybridRetriever
from src.safety.pii import redact_text
from src.workflow.audit import append_audit_event
from src.workflow.log_lookup import lookup_transaction
from src.workflow.risk_gate import RiskDecision, evaluate_risk


class TicketState(str, Enum):
    INTAKE = "INTAKE"
    POLICY_CHECK = "POLICY_CHECK"
    RISK_GATE = "RISK_GATE"
    AUTO_DRAFT = "AUTO_DRAFT"
    ESCALATE = "ESCALATE"
    NEED_INFO = "NEED_INFO"
    HUMAN_ACTION = "HUMAN_ACTION"
    CLOSED = "CLOSED"


@dataclass
class TriageResult:
    ticket_id: str
    state: TicketState
    intake: IntakeExtraction
    order_log: dict[str, Any] | None
    policy_citation: str
    decision: RiskDecision
    pii_entities_redacted: list[dict[str, str]] = field(default_factory=list)


def run_triage_workflow(
    ticket_id: str,
    ticket_text: str,
    clarification_turns: int = 0,
    retriever: HybridRetriever | None = None,
    override_auto_draft_max_inr: float | None = None,
    write_audit: bool = True,
) -> TriageResult:
    redacted, vault = redact_text(ticket_text, use_presidio=False)
    intake = extract_intake(redacted)
    # Deterministic structured order-log lookup (NEVER embeddings!)
    order_log = lookup_transaction(intake.transaction_id) if intake.transaction_id else None

    # Hybrid policy RAG lookup
    active_ret = retriever
    if active_ret is None:
        active_ret = HybridRetriever()
        active_ret.load_index(load_dense=True)
    q = "Swiggy refund policy failed payment cancellation" if intake.dispute_type == "payment_debited_order_failed" else "Swiggy refund policy missing item"
    chunks, _ = active_ret.retrieve(q, mode="C", top_k=2)
    citation = f"[{chunks[0].doc_id} §{chunks[0].section}, p.{chunks[0].page}]" if chunks else "Cannot verify in policy — escalate to specialist"

    features = {
        "prompt_injection_detected": intake.prompt_injection_detected,
        "missing_required_fields": bool(intake.missing_fields),
        "clarification_turns": clarification_turns,
        "amount_inr": intake.amount_inr or 0.0,
        "dispute_type": intake.dispute_type,
        "claims_last_30d": (order_log or {}).get("claims_last_30d", 0),
        "delivery_event": (order_log or {}).get("delivery_event", "unknown"),
        "payment_status": (order_log or {}).get("payment_status", "unknown"),
    }
    decision = evaluate_risk(features, override_auto_draft_max_inr=override_auto_draft_max_inr)
    state = TicketState(decision.route)
    if write_audit:
        append_audit_event(ticket_id, TicketState.RISK_GATE.value, state.value, {"reasons": decision.reasons, "refund_rail": decision.refund_rail})
    return TriageResult(ticket_id, state, intake, order_log, citation, decision, vault.entity_summary)
