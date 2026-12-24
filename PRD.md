# Product Requirements Document (PRD) — Swiggy Dispute & Policy Copilot

*Phase 1 Scaffold — Metrics and calibrated thresholds will be populated after Phase 5–6 runs.*

## 1. User & Persona
- **Primary User:** Swiggy-style customer support agents handling order refunds & failed payments
- **Domain Focus:** Missing/wrong items, late delivery, payment-debited-but-order-failed, micro-refunds (configurable ₹500 threshold), serial-claim abuse detection, and wallet-credit vs. original-source refund routing.

## 2. Problem Statement
- Policy lookup across RBI/NPCI circulars, card network guides, and T&Cs takes 5–10 minutes per ticket.
- Unconstrained chatbots hallucinate deadlines, fee waivers, or refund eligibility, creating regulatory/compliance exposure.
- Full automation without deterministic escalation traps frustrated users or creates unsafe financial actions.

## 3. Jobs-to-be-Done
1. *When reviewing a dispute*, get an instant, citation-verified policy ruling or a clear "Cannot verify" escalation.
2. *When triaging high ticket volume*, auto-draft clear low-risk resolutions for 1-click approval while escalating ambiguous/high-risk tickets with a 30-second brief.

## 4. Success Metrics & Guardrails
- **North Star:** Verified resolution accuracy & simulated handling-time reduction.
- **Hard Guardrail:** **0% Unsafe Auto-Draft Rate** (zero unapproved money movement).
- **Quality Guardrails:** Citation accuracy, correct-abstention rate, PII redaction recall.

## 5. Non-Goals
- No direct production integration with live payment gateways, bank switches, or real PII.
- No autonomous fund reversals without human approval tokens.

## 6. Rollout Plan & Risks
- **Phase 1 (Shadow Mode):** Run behind ops agents; log suggestions without surfacing.
- **Phase 2 (Assisted Mode):** Surface cited answers + escalation briefs to agents.
- **Phase 3 (Limited Auto-Draft):** Enable 1-click auto-draft cards under ₹500 with continuous audit sampling.
