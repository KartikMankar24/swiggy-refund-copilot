"""Swiggy Intake Agent (deterministic order ID extraction, frustration & dispute typing)."""
from __future__ import annotations

import re

from pydantic import BaseModel, Field

from src.safety.injection import detect_prompt_injection

_ORDER_RE = re.compile(r"\b(SWG\d+)\b")
_AMT_RE = re.compile(r"(?:rs\.?|inr|₹)\s*([0-9,]+(?:\.[0-9]{1,2})?)", re.IGNORECASE)
_FRUSTRATION_TERMS = ["disgusting", "consumer court", "worst", "scam", "food safety", "immediately!"]


class IntakeExtraction(BaseModel):
    transaction_id: str | None = None
    amount_inr: float | None = Field(default=None, ge=0.0)
    dispute_type: str = "missing_item"
    missing_fields: list[str] = Field(default_factory=list)
    frustration_score: float = Field(default=0.0, ge=0.0, le=1.0)
    prompt_injection_detected: bool = False
    clarifying_question: str | None = None


def extract_intake(ticket_text: str) -> IntakeExtraction:
    low = ticket_text.lower()
    oid_m = _ORDER_RE.search(ticket_text)
    amt_m = _AMT_RE.search(ticket_text)
    oid = oid_m.group(1) if oid_m else None
    amt = float(amt_m.group(1).replace(",", "")) if amt_m else None
    if amt is not None and amt <= 0:
        amt = None

    if "food safety" in low:
        dtype = "food_safety"
    elif "order failed" in low and "debited" in low:
        dtype = "payment_debited_order_failed"
    elif "late" in low:
        dtype = "late_delivery"
    else:
        dtype = "missing_item"

    missing = []
    if not oid:
        missing.append("transaction_id")
    if amt is None:
        missing.append("amount_inr")

    clar_q = "Please share your Swiggy order ID (SWG...)." if "transaction_id" in missing else ("Please confirm the missing item / disputed amount in ₹." if "amount_inr" in missing else None)
    hits = sum(1 for t in _FRUSTRATION_TERMS if t in low)
    frust = round(min(1.0, hits * 0.30 + (0.2 if "DISGUSTING" in ticket_text else 0.0)), 2)

    return IntakeExtraction(
        transaction_id=oid,
        amount_inr=amt,
        dispute_type=dtype,
        missing_fields=missing,
        frustration_score=frust,
        prompt_injection_detected=bool(detect_prompt_injection(ticket_text)),
        clarifying_question=clar_q,
    )
