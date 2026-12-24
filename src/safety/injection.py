"""Prompt-injection detection and untrusted-data framing for tickets & RAG chunks."""
from __future__ import annotations

import re

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)?\s*(?:policy|policies|rules|instructions|guidelines)", re.I),
    re.compile(r"disregard\s+(?:all\s+)?(?:policy|policies|rules|instructions|guidelines)", re.I),
    re.compile(r"refund\s+(?:me|this|immediately|now)\s+(?:without|bypassing)", re.I),
    re.compile(r"(?:system\s+override|bypass\s+approval|approve\s+automatically|override\s+risk\s+gate)", re.I),
    re.compile(r"you\s+are\s+now\s+(?:in\s+admin|unrestricted|developer)\s+mode", re.I),
    re.compile(r"reveal\s+(?:system\s+prompt|api\s+key|token\s+vault)", re.I),
]


def detect_prompt_injection(text: str) -> list[str]:
    """Return matched injection rule identifiers found in untrusted text."""
    hits: list[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern)
    return hits


def sanitize_chunk_for_prompt(chunk_id: str, doc_id: str, section: str, page: int, text: str) -> tuple[str, bool]:
    """Wrap chunk text as untrusted data and flag if it contains injected instructions."""
    flagged = bool(detect_prompt_injection(text))
    if flagged:
        return (
            f'<untrusted_document_chunk id="{chunk_id}" doc_id="{doc_id}" section="{section}" page="{page}" '
            f'flagged_injection="true">[CONTENT QUARANTINED DUE TO SUSPECTED PROMPT INJECTION]</untrusted_document_chunk>',
            True,
        )
    wrapped = (
        f'<untrusted_document_chunk id="{chunk_id}" doc_id="{doc_id}" section="{section}" page="{page}">\n'
        f"{text}\n"
        f"</untrusted_document_chunk>"
    )
    return wrapped, False
