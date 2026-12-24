"""Deterministic structured lookup over data/synthetic_ledger.jsonl."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config_loader import get_repo_root


def lookup_transaction(transaction_id: str, rel_path: str = "data/synthetic_ledger.jsonl") -> dict[str, Any] | None:
    ledger_path: Path = get_repo_root() / rel_path
    if not ledger_path.exists():
        return None
    with ledger_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if record.get("transaction_id") == transaction_id:
                return record
    return None
