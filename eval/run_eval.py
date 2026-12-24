"""Reproducible RAG evaluation runner CLI (Phase 5 full implementation)."""
from __future__ import annotations

import argparse

from src.config_loader import load_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Project 1 RAG evaluation.")
    parser.add_argument("--config", choices=["A", "B", "C", "D"], default=None)
    args = parser.parse_args()
    settings = load_settings()
    mode = args.config or settings.get("retrieval_mode", "D")
    print(f"[{settings.get('company')}] Eval runner scaffold ready (mode={mode}). Populate eval_set_40.jsonl in Phase 4.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
