# Architectural & Product Decisions — Swiggy

| Date | Decision | Alternatives Considered | Rationale |
| :--- | :--- | :--- | :--- |
| 2026-12-16 | Use `faiss-cpu` with index files in `.cache/index/` | `chromadb` | Portable file-based local index on Windows + Python 3.12 without C++ build-tool/SQLite friction; cleanly gitignored. |
| 2026-12-16 | Pin CPU-only `torch` via PyTorch CPU wheel index | Default CUDA PyTorch wheels | Cuts per-`.venv` footprint from ~4 GB to ~700 MB and runs identically for small embeddings/cross-encoder on CPU. |
| 2026-12-16 | Resolve all paths dynamically via `pathlib` relative to repo root | Hardcoded absolute paths | Guarantees strict folder isolation across `Swiggy`, `Razorpay`, `PhonePe`, and `Swiggy` and portability across machines. |
| 2026-12-16 | Abstract LLM behind `LLMProvider` (`AnthropicProvider` + `MockProvider`) | Direct `anthropic` SDK calls everywhere | Enables deterministic offline CI/unit tests without API keys while supporting live Claude evaluation runs via `.env`. |
| 2026-12-16 | Deterministic YAML-driven `RiskGate` (no LLM routing) | LLM-based routing | Compliance safety invariant: LLMs may draft text, never decide money-movement routing. |
| 2026-12-16 | Config flag `retrieval_mode` (`A`/`B`/`C`/`D`) in `settings.yaml` | Separate scripts per ablation | Ensures reproducible A/B/C/D evaluation via `python -m eval.run_eval --config <mode>`. |
