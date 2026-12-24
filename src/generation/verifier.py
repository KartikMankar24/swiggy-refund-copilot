"""Deterministic post-generation citation & grounding verifier.

Checks:
1. Every non-empty sentence contains at least one inline citation [DOC-ID ...].
2. Every cited DOC-ID was actually present in the retrieved chunks.
3. Any quoted span ("...", >= 4 words) appears verbatim in the cited chunk text.
4. Numeric tokens (amounts/days/percentages/codes) appear in the cited source chunks.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

ABSTENTION_TEXT = "Cannot verify in policy — escalate to specialist"

_CITATION_RE = re.compile(r"\[([A-Z0-9][A-Z0-9_-]*)(?:\s+§[^,\]]+)?(?:,\s*p\.\d+)?\]")
_QUOTE_RE = re.compile(r'"([^"]{12,})"')
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)(?![A-Za-z0-9_])")


@dataclass
class VerificationResult:
    passed: bool
    abstained: bool
    failures: list[str] = field(default_factory=list)
    cited_doc_ids: list[str] = field(default_factory=list)


def _split_sentences(text: str) -> list[str]:
    # Split on sentence-ending punctuation followed by whitespace/newline or end of string
    cleaned = text.strip()
    if not cleaned:
        return []
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])|\n+", cleaned) if s.strip()]
    return parts


def verify_answer(answer: str, retrieved_chunks: list[dict[str, Any]]) -> VerificationResult:
    """Verify generated answer strictly against retrieved chunk dicts."""
    stripped = answer.strip()
    if stripped.startswith(ABSTENTION_TEXT):
        return VerificationResult(passed=True, abstained=True, failures=[], cited_doc_ids=[])

    failures: list[str] = []
    chunks_by_doc: dict[str, list[str]] = {}
    for ch in retrieved_chunks:
        chunks_by_doc.setdefault(str(ch["doc_id"]), []).append(str(ch["text"]))

    sentences = _split_sentences(stripped)
    if not sentences:
        return VerificationResult(passed=False, abstained=False, failures=["empty_answer"], cited_doc_ids=[])

    all_cited: list[str] = []
    for idx, sent in enumerate(sentences, start=1):
        cites = _CITATION_RE.findall(sent)
        if not cites:
            failures.append(f"sentence_{idx}_missing_citation")
            continue
        all_cited.extend(cites)

        # Check cited doc IDs exist in retrieved chunks
        for doc_id in cites:
            if doc_id not in chunks_by_doc:
                failures.append(f"sentence_{idx}_unretrieved_doc_id:{doc_id}")

        # Build combined source text for the cited docs in this sentence
        source_text = "\n".join(txt for d in cites for txt in chunks_by_doc.get(d, []))
        source_norm = re.sub(r"\s+", " ", source_text).lower()

        # Check verbatim quoted spans (>= 4 words)
        for q in _QUOTE_RE.findall(sent):
            if len(q.split()) >= 4:
                q_norm = re.sub(r"\s+", " ", q).lower()
                if q_norm not in source_norm:
                    failures.append(f"sentence_{idx}_quote_not_verbatim")

        # Check numeric fidelity (excluding citation page numbers & section markers)
        sent_no_cite = _CITATION_RE.sub("", sent)
        for num in _NUMBER_RE.findall(sent_no_cite):
            if source_text and num not in source_text:
                failures.append(f"sentence_{idx}_ungrounded_number:{num}")

    unique_cited = sorted(set(all_cited))
    return VerificationResult(
        passed=len(failures) == 0,
        abstained=False,
        failures=failures,
        cited_doc_ids=unique_cited,
    )
