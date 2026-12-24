# Swiggy — System Architecture

## Project 1: Dispute & Policy Compliance Copilot (Hybrid RAG)
```mermaid
flowchart LR
    U[User / Agent Query] --> PII[PII Redaction + In-Memory Vault]
    PII --> R[Query Router: Exact ID Boost]
    R --> BM25[BM25 Top 30]
    R --> Dense[Dense Top 30]
    BM25 --> RRF[Reciprocal Rank Fusion k=60]
    Dense --> RRF
    RRF --> Rerank[Cross-Encoder Reranker Top 5]
    Rerank --> Auth[Authority-Aware Ordering]
    Auth --> Gate{Score >= Threshold?}
    Gate -- No --> Abstain[Cannot verify in policy — escalate to specialist]
    Gate -- Yes --> Gen[LLM Provider: Grounded Answer]
    Gen --> Ver[Deterministic Citation Verifier]
    Ver -- Fail x2 --> Abstain
    Ver -- Pass --> Reins[Re-insert PII Tokens for Human View]
```

## Project 2: Chargeback & Refund Triage State Machine
```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> NEED_INFO: Missing required field & turns < 2
    NEED_INFO --> INTAKE: User reply
    NEED_INFO --> ESCALATE: Max turns (2) or high frustration
    INTAKE --> POLICY_CHECK: Required fields extracted
    POLICY_CHECK --> RISK_GATE: Grounded citations or ABSTAIN
    RISK_GATE --> AUTO_DRAFT: Deterministic rules pass (low risk)
    RISK_GATE --> ESCALATE: High risk / mismatch / abstain / ambiguous
    AUTO_DRAFT --> HUMAN_ACTION: Human [Approve / Edit / Escalate]
    ESCALATE --> HUMAN_ACTION: Human reviews 1-screen brief
    HUMAN_ACTION --> CLOSED: Logged to hash-chained audit & ledger stub
```
