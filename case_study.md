# Case Study — Swiggy Quick-Commerce Refund & Fraud-Gate Copilot

## 1. Problem
Quick-commerce refunds combine structured delivery/payment events with refund policies under tight latency budgets—requiring instant micro-refund drafting for clear-cut short-item orders while blocking serial-claim abuse and food-safety escalations.

## 2. Architecture & Honest Corpus Note
- **Dual-source retrieval:** Policy documents use Hybrid RAG (`120` verified chunks from `IN-DPDP-2023`, `RBI-TAT-2019`, `RBI-PPI-LIAB-2019`, `RBI-LIAB-2017`, `US-REGE-1005-11`). Structured order/delivery/payment logs use deterministic tool lookups (`src/workflow/log_lookup.py`), never embeddings.
- **Unverified exclusions:** `IN-ECOM-RULES-2020` (404), `NPCI-UPI-CIRCULARS` (403), and JS-rendered `swiggy.com` policy pages (0 static HTML chunks) were strictly excluded as `UNVERIFIED`.

## 3. Measured Results
- **Tests:** `20/20 passed` (`pytest`)
- **200 `SYNTHETIC` tickets:** **`0.0%` Unsafe Auto-Draft Rate** (`0/200`), `1.000` routing accuracy *(templated synthetic suite)*, `44` `SWIGGY_WALLET` / `48` `ORIGINAL_SOURCE` auto-drafts, `53.04 ms` p50 / `66.96 ms` p95.
- **Swiggy-specific RAG A–D `eval_set_40`:** `not yet measured` (next step after adding static/headless-verified Swiggy policy text).
