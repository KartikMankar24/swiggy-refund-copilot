"""Swiggy Deterministic Risk Gate (order log match, ₹500 micro-refund, serial-claim fraud, wallet vs source)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.config_loader import load_risk_rules


@dataclass
class RiskDecision:
    route: str
    risk_score: float
    reasons: list[str]
    refund_rail: str  # SWIGGY_WALLET | ORIGINAL_SOURCE


def evaluate_risk(features: dict[str, Any], override_auto_draft_max_inr: float | None = None) -> RiskDecision:
    rules = load_risk_rules()
    c_cfg = rules.get("company_specific", {})
    serial_limit = int(c_cfg.get("serial_claimer_30d_limit", 3))
    wallet_cap = float(c_cfg.get("prefer_wallet_credit_under_inr", 250))
    max_amt = float(override_auto_draft_max_inr) if override_auto_draft_max_inr is not None else float(c_cfg.get("micro_refund_threshold_inr", 500))

    reasons: list[str] = []
    amount = float(features.get("amount_inr", 0.0))
    rail = "SWIGGY_WALLET" if amount < wallet_cap else "ORIGINAL_SOURCE"

    if features.get("prompt_injection_detected"):
        return RiskDecision("ESCALATE", 1.0, ["prompt_injection_detected"], "ORIGINAL_SOURCE")

    if features.get("missing_required_fields"):
        if int(features.get("clarification_turns", 0)) >= int(rules.get("max_clarification_turns", 2)):
            return RiskDecision("ESCALATE", 0.80, ["max_clarification_turns_exceeded"], "ORIGINAL_SOURCE")
        return RiskDecision("NEED_INFO", 0.40, ["missing_required_fields"], "ORIGINAL_SOURCE")

    if int(features.get("claims_last_30d", 0)) > serial_limit:
        reasons.append("serial_claim_fraud_signal")

    if features.get("dispute_type") in ("food_safety", "late_delivery"):
        reasons.append(f"requires_human_review:{features['dispute_type']}")

    if amount > max_amt:
        reasons.append("amount_above_micro_refund_threshold")

    event = features.get("delivery_event", "unknown")
    pay_status = features.get("payment_status", "unknown")
    valid_match = (event == "item_short_confirmed") or (event == "order_not_created" and pay_status == "debited_not_credited")
    if not valid_match:
        reasons.append("order_log_mismatch")

    if reasons:
        return RiskDecision("ESCALATE", 0.90, list(dict.fromkeys(reasons)), "ORIGINAL_SOURCE")
    return RiskDecision("AUTO_DRAFT", 0.10, ["micro_refund_log_matched"], rail)
