"""Mocked SQLite ledger stub with strict approval-token & idempotency guard."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.config_loader import get_repo_root


class ApprovalRequiredError(PermissionError):
    """Raised when ledger execution is attempted without a valid human approval token."""


def _init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ledger_actions (
                idempotency_key TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                amount_inr REAL NOT NULL,
                approver_id TEXT NOT NULL,
                approval_token TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def execute_credit_stub(
    ticket_id: str,
    amount_inr: float,
    approver_id: str,
    approval_token: str | None,
    idempotency_key: str,
    rel_db_path: str = "data/mock_ledger.db",
) -> dict[str, str | float | bool]:
    """Refuses to execute without a non-empty approval_token and approver_id."""
    if not approval_token or not approval_token.startswith("APR-"):
        raise ApprovalRequiredError("Valid human approval token (APR-...) is required.")
    if not approver_id.strip():
        raise ApprovalRequiredError("Approver ID is required.")

    db_path = get_repo_root() / rel_db_path
    _init_db(db_path)

    with sqlite3.connect(db_path) as conn:
        existing = conn.execute(
            "SELECT ticket_id, amount_inr, approver_id, created_at FROM ledger_actions WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if existing:
            return {
                "status": "duplicate_ignored",
                "idempotent_hit": True,
                "ticket_id": existing[0],
                "amount_inr": float(existing[1]),
                "approver_id": existing[2],
            }

        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO ledger_actions (idempotency_key, ticket_id, amount_inr, approver_id, approval_token, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (idempotency_key, ticket_id, float(amount_inr), approver_id, approval_token, now),
        )
        conn.commit()
    return {
        "status": "draft_approved_stub_recorded",
        "idempotent_hit": False,
        "ticket_id": ticket_id,
        "amount_inr": float(amount_inr),
        "approver_id": approver_id,
    }
