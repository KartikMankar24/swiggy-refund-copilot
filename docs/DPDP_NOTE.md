# DPDP Act 2023 & Privacy Engineering Note (Swiggy)

1. **Data Minimisation:** Only ticket fields required for policy/log verification are processed; raw PII is stripped before any LLM call.
2. **Reversible Tokenization:** Detected identifiers (card PAN via Luhn, Aadhaar, PAN, phone, email, UPI VPA, bank account, IFSC, names) are replaced with deterministic placeholders (`<VPA_1>`, `<PHONE_1>`) using an **in-memory only** vault.
3. **Purpose Limitation & Retention:** Default raw PII retention is **zero** (`retention = none`). Audit logs store redacted text and cryptographic hash chains, never the raw token vault.
4. **Synthetic Data Only:** All tickets and ledger records in this portfolio project are synthetic; no real customer or transaction data is used.
5. **Production Gaps:** A production deployment would additionally require VPC-isolated LLM inference or formal DPA, KMS-backed envelope encryption, role-based access control (RBAC) on unredacted views, consent-artifact tracking, and automated DPDP erasure workflows.
