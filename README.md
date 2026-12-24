# Swiggy — Dispute & Policy Compliance Copilot + Triage Copilot

> **Disclaimer:** Independent portfolio project built using publicly available documents and synthetic data. Not affiliated with or endorsed by Razorpay, PhonePe, Swiggy, RBI, or NPCI. Not legal or financial advice.

## Summary
1. **Project 1 (Hybrid RAG):** Grounded policy assistant (Swiggy-style customer support agents handling order refunds & failed payments) combining BM25 + dense retrieval + cross-encoder reranking with strict citation verification and safe abstention.
2. **Project 2 (HITL Triage Copilot):** Deterministic state-machine workflow (`INTAKE -> POLICY_CHECK -> RISK_GATE -> HUMAN_ACTION`) with PII redaction, hash-chained audit logs, and a mocked ledger stub requiring a valid human approval token.
3. **Company Tailoring (Swiggy):** Missing/wrong items, late delivery, payment-debited-but-order-failed, micro-refunds (configurable ₹500 threshold), serial-claim abuse detection, and wallet-credit vs. original-source refund routing.
4. **Safety Invariant:** Never executes money movement autonomously; drafts only for human approval.
5. **Status:** Phase 1 scaffold complete — eval metrics are **not yet measured**.

## Evaluation Results (Project 1: Configs A–D)
| Config | Recall@5 | MRR | Citation Accuracy | Correct Abstain | Latency p50/p95 | Cost/Query |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| A–D (Swiggy-specific `eval_set_40`) | not yet measured | not yet measured | not yet measured | not yet measured | not yet measured | not yet measured |

*(Note: Core shared Hybrid RAG A–D ablation was benchmarked on `Razorpay\`'s 40-question set; Swiggy indexes `5/10` verified regulatory/statute docs / `120` chunks. JS-rendered `swiggy.com` pages returned 0 static HTML chunks and were strictly marked `UNVERIFIED`.)*

## Project 2 Results (200 `SYNTHETIC` Order Refund Tickets)
- **Unsafe Auto-Draft Rate:** **0.0%** (`0/200`) | **Routing Accuracy:** `1.000` *(templated synthetic suite)*
- **Refund Rail Split (Auto-Draft):** `44` `SWIGGY_WALLET` (`< ₹250`) / `48` `ORIGINAL_SOURCE` (`₹250–₹500`)
- **Latency:** `53.04 ms` p50 / `66.96 ms` p95 | Chart: `eval/results/threshold_sensitivity.png`

## Resume Bullets (Strictly From Measured Results)
- Architected a dual-source quick-commerce refund copilot combining Hybrid RAG policy retrieval (`120` verified statutory/regulatory chunks) with deterministic structured order/delivery log lookup (never embedding transactional logs).
- Implemented configurable `₹500` micro-refund auto-draft gating, serial-claimer fraud detection (`>3` claims/30d), and `SWIGGY_WALLET` vs `ORIGINAL_SOURCE` refund rail selection (`44` wallet / `48` source); achieved **`0.0%` unsafe auto-draft rate** across 200 synthetic tickets (`53.04 ms` p50).
- Enforced strict source verification (honestly excluding JS-rendered SPAs and 404 docs as `UNVERIFIED`) alongside DPDP-aligned PII redaction and approval-token ledger guards.

## Screenshots (To be captured in Phase 8)
- `docs/screenshots/p1_cited_answer.png` — Grounded policy answer with inline citations
- `docs/screenshots/p1_abstention.png` — Safe abstention on out-of-scope query
- `docs/screenshots/p2_auto_draft.png` — Low-risk 1-click approval card
- `docs/screenshots/p2_escalation_brief.png` — 1-screen Human Escalation Brief & audit trail

## Quickstart (Windows PowerShell)
```powershell
.\scripts\setup.ps1
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m eval.run_eval --config D
```

## OneDrive Sync Warning
This folder resides under OneDrive. **Exclude `.venv/`, `.cache/`, `data/raw/`, `data/audit/`, and `data/mock_ledger.db` from OneDrive sync** (or pause sync during installs/indexing) to avoid thousands of small-file sync conflicts and heavy bandwidth usage from local Python packages and model weights.
