"""Full PII redaction and reversible in-memory token vault (DPDP-aligned).

Handles:
- Credit/debit card numbers (Luhn-validated only)
- Aadhaar (12-digit with optional spaces/hyphens, starting 2-9)
- PAN ([A-Z]{5}[0-9]{4}[A-Z])
- Indian phone numbers (+91 / 10-digit starting 6-9)
- Email addresses (disambiguated from UPI VPAs by email TLD check)
- UPI VPAs (user@handle)
- Bank account numbers (contextual keywords: acct/account/a/c)
- IFSC codes ([A-Z]{4}0[A-Z0-9]{6})
- Person names (Presidio NER when spaCy model is installed, plus contextual fallback)

Safety invariant: TokenVault lives purely in memory and is NEVER logged or sent to any LLM.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def luhn_valid(digits: str) -> bool:
    nums = [int(c) for c in digits if c.isdigit()]
    if not (13 <= len(nums) <= 19):
        return False
    total = 0
    for idx, val in enumerate(reversed(nums)):
        if idx % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


@dataclass
class TokenVault:
    """In-memory bidirectional mapping between placeholders and raw PII."""

    _token_to_raw: dict[str, str] = field(default_factory=dict)
    _raw_to_token: dict[str, str] = field(default_factory=dict)
    _counters: dict[str, int] = field(default_factory=dict)
    _entities_found: list[dict[str, str]] = field(default_factory=list)

    def tokenize(self, entity_type: str, raw_value: str) -> str:
        if raw_value in self._raw_to_token:
            return self._raw_to_token[raw_value]
        idx = self._counters.get(entity_type, 0) + 1
        self._counters[entity_type] = idx
        token = f"<{entity_type}_{idx}>"
        self._raw_to_token[raw_value] = token
        self._token_to_raw[token] = raw_value
        self._entities_found.append({"entity_type": entity_type, "token": token})
        return token

    def restore(self, text: str) -> str:
        restored = text
        for token, raw in self._token_to_raw.items():
            restored = restored.replace(token, raw)
        return restored

    @property
    def entity_summary(self) -> list[dict[str, str]]:
        """Returns ONLY entity types and tokens, never raw values."""
        return list(self._entities_found)


# Compiled India-specific & payment patterns (ordered most-specific first)
_EMAIL_RE = re.compile(
    r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.(?:com|in|org|net|co\.in|co|io|edu|gov|ai|biz|info)\b",
    re.IGNORECASE,
)
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_VPA_RE = re.compile(r"\b[a-zA-Z0-9._-]{2,}@[a-zA-Z][a-zA-Z0-9]{1,}\b")
_AADHAAR_RE = re.compile(
    r"(?<![\d+])(?<!\d[\s-])(?:[2-9][0-9]{3}[\s-][0-9]{4}[\s-][0-9]{4}|[2-9][0-9]{11})(?![\s-]\d)(?!\d)"
)
_CARD_CANDIDATE_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_BANK_ACCT_RE = re.compile(
    r"\b(?:acct?|account|a/c)\s*(?:no\.?|number|#|:|-)?\s*([0-9]{9,18})\b",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"(?<![A-Za-z0-9])(?:\+91[\s-]?|91[\s-])?[6-9][0-9]{9}(?![A-Za-z0-9])")
_NAME_INTRO_RE = re.compile(
    r"(?:\b[Mm]y name is|\b[Nn]ame\s*[:=-]|\b[Cc]ustomer\s*[:=-]|\b[Cc]ardholder\s*[:=-]|\b[Ii] am)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b"
)

_PRESIDIO_ANALYZER: Any = None
_PRESIDIO_TRIED = False


def _get_presidio_analyzer() -> Any:
    """Lazy-load Presidio Analyzer if spaCy model is available; gracefully skip offline."""
    global _PRESIDIO_ANALYZER, _PRESIDIO_TRIED
    if _PRESIDIO_TRIED:
        return _PRESIDIO_ANALYZER
    _PRESIDIO_TRIED = True
    try:
        import spacy
        from presidio_analyzer import AnalyzerEngine

        if spacy.util.is_package("en_core_web_sm"):
            _PRESIDIO_ANALYZER = AnalyzerEngine()
    except (ImportError, OSError, RuntimeError):
        _PRESIDIO_ANALYZER = None
    return _PRESIDIO_ANALYZER


def redact_text(
    text: str,
    vault: TokenVault | None = None,
    use_presidio: bool = True,
) -> tuple[str, TokenVault]:
    """Redact PII into stable tokens and return (redacted_text, in_memory_vault)."""
    active_vault = vault if vault is not None else TokenVault()
    redacted = text

    # 1. Card numbers (strictly Luhn-validated)
    def _sub_card(match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = "".join(ch for ch in raw if ch.isdigit())
        if len(digits) in (13, 14, 15, 16, 19) and luhn_valid(digits):
            return active_vault.tokenize("CARD", raw)
        return raw

    redacted = _CARD_CANDIDATE_RE.sub(_sub_card, redacted)

    # 2. Bank account numbers (keyword-contextualized to avoid matching order IDs)
    def _sub_acct(match: re.Match[str]) -> str:
        acct = match.group(1)
        token = active_vault.tokenize("BANK_ACCT", acct)
        full = match.group(0)
        return full.replace(acct, token, 1)

    redacted = _BANK_ACCT_RE.sub(_sub_acct, redacted)

    # 3. Email before UPI VPA so emails never get tagged as VPA
    redacted = _EMAIL_RE.sub(lambda m: active_vault.tokenize("EMAIL", m.group(0)), redacted)

    # 4. PAN, IFSC, UPI VPA
    redacted = _PAN_RE.sub(lambda m: active_vault.tokenize("PAN", m.group(0)), redacted)
    redacted = _IFSC_RE.sub(lambda m: active_vault.tokenize("IFSC", m.group(0)), redacted)
    redacted = _VPA_RE.sub(lambda m: active_vault.tokenize("VPA", m.group(0)), redacted)

    # 5. Indian phone numbers before Aadhaar so +91XXXXXXXXXX is never misclassified as Aadhaar
    redacted = _PHONE_RE.sub(lambda m: active_vault.tokenize("PHONE", m.group(0)), redacted)

    # 6. Aadhaar (12-digit starting 2-9)
    redacted = _AADHAAR_RE.sub(lambda m: active_vault.tokenize("AADHAAR", m.group(0)), redacted)

    # 7. Contextual person names
    def _sub_name(match: re.Match[str]) -> str:
        name = match.group(1)
        token = active_vault.tokenize("PERSON", name)
        return match.group(0).replace(name, token, 1)

    redacted = _NAME_INTRO_RE.sub(_sub_name, redacted)

    # 8. Optional Presidio PERSON NER (if en_core_web_sm is installed)
    if use_presidio:
        analyzer = _get_presidio_analyzer()
        if analyzer is not None:
            results = analyzer.analyze(text=redacted, entities=["PERSON"], language="en")
            for res in sorted(results, key=lambda r: r.start, reverse=True):
                if res.score < 0.7:
                    continue
                span = redacted[res.start : res.end]
                if span.startswith("<") and span.endswith(">"):
                    continue
                tok = active_vault.tokenize("PERSON", span)
                redacted = redacted[: res.start] + tok + redacted[res.end :]

    return redacted, active_vault
