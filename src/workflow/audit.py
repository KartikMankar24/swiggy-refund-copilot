"""Append-only hash-chained audit logger."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config_loader import get_repo_root


def append_audit_event(
    ticket_id: str,
    from_state: str,
    to_state: str,
    metadata: dict[str, Any] | None = None,
    rel_path: str = "data/audit/audit.jsonl",
) -> dict[str, Any]:
    path: Path = get_repo_root() / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    prev_hash = "GENESIS"
    if path.exists():
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            prev_hash = json.loads(lines[-1]).get("entry_hash", "GENESIS")

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ticket_id": ticket_id,
        "from_state": from_state,
        "to_state": to_state,
        "metadata": metadata or {},
        "prev_hash": prev_hash,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    payload["entry_hash"] = digest
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload) + "\n")
    return payload
