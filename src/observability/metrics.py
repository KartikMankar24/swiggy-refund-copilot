"""Stage timers, token/cost tracker, and JSONL query logger."""
from __future__ import annotations

import json
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from src.config_loader import get_repo_root, load_settings


@dataclass
class QueryTrace:
    query_id: str
    retrieval_mode: str
    stage_ms: dict[str, float] = field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    cost_inr: float = 0.0
    chunks_used: list[str] = field(default_factory=list)
    verifier_passed: bool = False
    abstained: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @contextmanager
    def time_stage(self, name: str) -> Iterator[None]:
        start = time.perf_counter()
        try:
            yield
        finally:
            self.stage_ms[name] = round((time.perf_counter() - start) * 1000.0, 2)

    def add_usage(self, input_tokens: int, output_tokens: int) -> None:
        settings = load_settings()
        rates = settings.get("cost_rates_usd_per_1m", {})
        in_rate = float(rates.get("input", 3.0))
        out_rate = float(rates.get("output", 15.0))
        fx = float(rates.get("usd_to_inr", 84.0))
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cost_usd = round((self.input_tokens * in_rate + self.output_tokens * out_rate) / 1_000_000.0, 6)
        self.cost_inr = round(self.cost_usd * fx, 4)

    def write_jsonl(self, rel_path: str = "data/audit/query_log.jsonl") -> Path:
        out_path = get_repo_root() / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "timestamp": self.timestamp,
            "query_id": self.query_id,
            "retrieval_mode": self.retrieval_mode,
            "stage_ms": self.stage_ms,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_usd": self.cost_usd,
            "cost_inr": self.cost_inr,
            "chunks_used": self.chunks_used,
            "verifier_passed": self.verifier_passed,
            "abstained": self.abstained,
        }
        with out_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload) + "\n")
        return out_path
