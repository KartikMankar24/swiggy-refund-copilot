from __future__ import annotations

import json
from pathlib import Path

from src.config_loader import get_repo_root, load_pii_patterns
from src.safety.pii import luhn_valid, redact_text


def test_pii_config_loaded() -> None:
    cfg = load_pii_patterns()
    assert cfg["enabled"] is True
    assert "UPI_VPA" in cfg["india_regex_patterns"]


def test_basic_pan_and_vpa_redaction_and_restore() -> None:
    sample = "My PAN is ABCDE1234F and UPI is kartik.test@okaxis."
    redacted, vault = redact_text(sample, use_presidio=False)
    assert "ABCDE1234F" not in redacted
    assert "kartik.test@okaxis" not in redacted
    assert "<PAN_1>" in redacted
    assert "<VPA_1>" in redacted
    assert vault.restore(redacted) == sample


def test_luhn_validator() -> None:
    assert luhn_valid("4111111111111111") is True
    assert luhn_valid("4111111111111112") is False


def test_pii_benchmark_55_samples_precision_and_recall() -> None:
    samples_path: Path = get_repo_root() / "eval" / "pii_samples.jsonl"
    samples = [json.loads(ln) for ln in samples_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(samples) >= 50

    tp = fp = fn = 0
    for row in samples:
        expected = set(row["expected"])
        _, vault = redact_text(row["text"], use_presidio=False)
        predicted = {item["entity_type"] for item in vault.entity_summary}

        tp += len(expected & predicted)
        fp += len(predicted - expected)
        fn += len(expected - predicted)

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    assert precision >= 0.95, f"PII precision too low: {precision:.3f} (tp={tp}, fp={fp}, fn={fn})"
    assert recall >= 0.95, f"PII recall too low: {recall:.3f} (tp={tp}, fp={fp}, fn={fn})"
