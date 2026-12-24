"""Swiggy Project 2 evaluation runner (200 SYNTHETIC tickets + serial-claim & rail metrics)."""
from __future__ import annotations

import json
import time
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.config_loader import get_repo_root
from src.retrieval.pipeline import HybridRetriever
from src.workflow.state_machine import run_triage_workflow


def main() -> int:
    root = get_repo_root()
    results_dir = root / "eval" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    tickets = [json.loads(ln) for ln in (root / "data" / "synthetic_tickets.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]

    retriever = HybridRetriever()
    retriever.load_index(load_dense=True)

    routes = ["AUTO_DRAFT", "ESCALATE", "NEED_INFO"]
    confusion = {g: {p: 0 for p in routes} for g in routes}
    correct = unsafe = over_esc = 0
    latencies: list[float] = []
    rails: Counter[str] = Counter()

    for t in tickets:
        t0 = time.perf_counter()
        res = run_triage_workflow(
            t["ticket_id"],
            t["text"],
            clarification_turns=t.get("clarification_turns", 0),
            retriever=retriever,
            write_audit=False,
        )
        latencies.append((time.perf_counter() - t0) * 1000.0)
        g, p = t["gold_route"], res.decision.route
        confusion[g][p] += 1
        if res.decision.route == "AUTO_DRAFT":
            rails[res.decision.refund_rail] += 1
        if g == p:
            correct += 1
        if g == "ESCALATE" and p == "AUTO_DRAFT":
            unsafe += 1
        if g == "AUTO_DRAFT" and p == "ESCALATE":
            over_esc += 1

    n = len(tickets)
    sweep = []
    for thr in [200, 350, 500, 750, 1000, 1500, 2000]:
        auto_n = unsafe_n = 0
        for t in tickets:
            res = run_triage_workflow(t["ticket_id"], t["text"], clarification_turns=t.get("clarification_turns", 0), retriever=retriever, override_auto_draft_max_inr=float(thr), write_audit=False)
            if res.decision.route == "AUTO_DRAFT":
                auto_n += 1
                if t["gold_route"] == "ESCALATE":
                    unsafe_n += 1
        sweep.append({"threshold_inr": thr, "auto_draft_rate": round(auto_n / n, 4), "unsafe_auto_draft_rate": round(unsafe_n / n, 4)})

    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    ax.plot([s["threshold_inr"] for s in sweep], [s["auto_draft_rate"] * 100 for s in sweep], marker="o", label="Micro-Refund Auto-Draft Rate (%)")
    ax.plot([s["threshold_inr"] for s in sweep], [s["unsafe_auto_draft_rate"] * 100 for s in sweep], marker="s", color="#e45756", label="Unsafe Auto-Draft Rate (%)")
    ax.axvline(500, color="#54a24b", linestyle="--", label="Default Threshold (₹500)")
    ax.set_xlabel("Micro-Refund Threshold (₹)")
    ax.set_ylabel("Share of Tickets (%)")
    ax.set_title("Swiggy Refund Triage — Threshold Sensitivity (₹200 to ₹2000)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    fig.savefig(results_dir / "threshold_sensitivity.png", dpi=150)
    plt.close(fig)

    summary = {
        "n_tickets": n,
        "routing_accuracy": round(correct / n, 4),
        "unsafe_auto_draft_count": unsafe,
        "unsafe_auto_draft_rate": round(unsafe / n, 4),
        "over_escalation_rate": round(over_esc / n, 4),
        "auto_draft_refund_rails": dict(rails),
        "latency_p50_ms": round(float(np.percentile(latencies, 50)), 2),
        "latency_p95_ms": round(float(np.percentile(latencies, 95)), 2),
        "confusion_matrix": confusion,
        "threshold_sweep": sweep,
    }
    (results_dir / "ticket_eval_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SWIGGY_TICKET_EVAL:", json.dumps({k: v for k, v in summary.items() if k != "threshold_sweep"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
