# Evaluation Metrics & Simulation Assumptions (Swiggy)

## Project 1 (Hybrid RAG) Metrics
- **Recall@5 & MRR:** Measured against gold `doc_id + section` in `eval/eval_set_40.jsonl`.
- **Citation Precision & Citation Accuracy:** Share of citations pointing to retrieved chunks that genuinely support the sentence claim.
- **Faithfulness / Hallucination Rate:** Share of claims verified directly against cited chunks.
- **Correct-Abstention & False-Abstention Rates:** Performance on the 7 out-of-scope traps vs. answerable queries.
- **Latency (p50/p95) & Cost per Query (₹ and $):** Measured by `src/observability/`.

## Project 2 (Triage Copilot) Metrics
- **Extraction Field-Level F1 & Exact Match:** Transaction ID and amount accuracy on `data/synthetic_tickets.jsonl`.
- **Routing Accuracy & Confusion Matrix:** `AUTO_DRAFT` vs. `ESCALATE` vs. `NEED_INFO`.
- **Unsafe Auto-Draft Rate:** Tickets that should have escalated (`ESCALATE`) but were routed to `AUTO_DRAFT`. **Target = 0%.**
- **Simulated Handling Time:** Explicitly labeled simulation comparing baseline manual review (assumption: 420s/ticket) vs. brief-assisted (assumption: 45s/ticket) vs. 1-click auto-draft approval (assumption: 15s/ticket).
- **Company-specific note:** Micro-refund auto-draft eligibility rate under ₹500 threshold
