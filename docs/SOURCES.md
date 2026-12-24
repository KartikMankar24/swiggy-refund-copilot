# Swiggy — Candidate Public Corpus Sources

> **Status:** Phase 1 scaffold. All candidate URLs remain **UNVERIFIED** until fetched,
> hashed (SHA-256), and logged in `data/sources_manifest.csv` by `scripts/fetch_corpus.py`.

## Tailored Corpus Emphasis
Swiggy public T&Cs/refund/cancellation pages, Consumer Protection (E-Commerce) Rules 2020, RBI TAT circular for failed payments, DPDP Act 2023 & Rules, and relevant NPCI UPI material.

## Authority Hierarchy
1. `statute` (e.g., DPDP Act 2023, Consumer Protection Act / E-Commerce Rules 2020)
2. `regulator_circular` (e.g., RBI Master Directions, RBI TAT Circular, RBI Ombudsman Scheme; CFPB Reg E comparator)
3. `network_rule` (e.g., NPCI UPI Procedural Guidelines / UDIR, Visa/Mastercard/RuPay public guides)
4. `company_policy` (Public T&Cs, help/dispute pages, grievance redressal)
