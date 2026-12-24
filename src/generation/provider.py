"""LLM provider interface supporting Mock, Anthropic, Gemini, and OpenAI providers.

Environment variables (loaded from .env automatically if present):
- LLM_PROVIDER: mock | anthropic | gemini | openai  (overrides settings.yaml default)
- ANTHROPIC_API_KEY / ANTHROPIC_MODEL
- GEMINI_API_KEY / GEMINI_MODEL (default: gemini-2.5-flash)
- OPENAI_API_KEY / OPENAI_MODEL (default: gpt-4o-mini)

GeminiProvider and OpenAIProvider use httpx directly (zero extra dependencies).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Protocol

import httpx
from dotenv import load_dotenv

ABSTENTION_TEXT = "Cannot verify in policy — escalate to specialist"


@dataclass
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    model: str


class LLMProvider(Protocol):
    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 800) -> LLMResponse: ...


class MockProvider:
    """Deterministic offline provider for key-free unit/integration tests and baseline runs."""

    _CHUNK_RE = re.compile(
        r'<untrusted_document_chunk[^>]*doc_id="([^"]+)"[^>]*section="([^"]+)"[^>]*page="(\d+)"[^>]*>(.*?)</untrusted_document_chunk>',
        re.DOTALL,
    )

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 800) -> LLMResponse:
        in_tok = max(1, len(system_prompt.split()) + len(user_prompt.split()))
        matches = [m for m in self._CHUNK_RE.finditer(user_prompt) if "QUARANTINED" not in m.group(4)]
        if not matches:
            return LLMResponse(text=ABSTENTION_TEXT, input_tokens=in_tok, output_tokens=8, model="mock-deterministic")

        m = matches[0]
        doc_id, section, page, body = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        lines = [ln.strip() for ln in body.splitlines() if ln.strip() and len(ln.strip()) > 25]
        snippet = lines[0] if lines else body[:180].strip()
        snippet = snippet.rstrip(".")
        if len(snippet) > 220:
            snippet = snippet[:220].rsplit(" ", 1)[0]
        answer = f"{snippet} [{doc_id} §{section}, p.{page}]."
        return LLMResponse(
            text=answer,
            input_tokens=in_tok,
            output_tokens=max(1, len(answer.split())),
            model="mock-deterministic",
        )


class AnthropicProvider:
    """Live Anthropic Messages API provider (key strictly read from ANTHROPIC_API_KEY env var)."""

    def __init__(self, model: str | None = None) -> None:
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set. Use LLM_PROVIDER=mock for offline runs.")
        import anthropic

        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 800) -> LLMResponse:
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=0.0,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text").strip()
        return LLMResponse(
            text=text,
            input_tokens=int(msg.usage.input_tokens),
            output_tokens=int(msg.usage.output_tokens),
            model=self.model,
        )


class GeminiProvider:
    """Live Google Gemini API provider using httpx REST calls (no extra SDK required)."""

    def __init__(self, model: str | None = None, timeout: float = 60.0) -> None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set. Set GEMINI_API_KEY in .env or environment.")
        self.api_key = api_key
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.timeout = timeout

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 800) -> LLMResponse:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.0, "maxOutputTokens": max_tokens},
        }
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        candidates = data.get("candidates") or []
        text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(str(p.get("text", "")) for p in parts).strip()
        usage = data.get("usageMetadata") or {}
        in_tok = int(usage.get("promptTokenCount", len(system_prompt.split()) + len(user_prompt.split())))
        out_tok = int(usage.get("candidatesTokenCount", max(1, len(text.split()))))
        return LLMResponse(text=text or ABSTENTION_TEXT, input_tokens=in_tok, output_tokens=out_tok, model=self.model)


class OpenAIProvider:
    """Live OpenAI Chat Completions API provider using httpx REST calls (no extra SDK required)."""

    def __init__(self, model: str | None = None, timeout: float = 60.0) -> None:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise ValueError("OPENAI_API_KEY is not set. Set OPENAI_API_KEY in .env or environment.")
        self.api_key = api_key
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.timeout = timeout

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 800) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        choices = data.get("choices") or []
        text = str(choices[0].get("message", {}).get("content", "")).strip() if choices else ""
        usage = data.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens", len(system_prompt.split()) + len(user_prompt.split())))
        out_tok = int(usage.get("completion_tokens", max(1, len(text.split()))))
        return LLMResponse(text=text or ABSTENTION_TEXT, input_tokens=in_tok, output_tokens=out_tok, model=self.model)


def get_provider(provider_name: str | None = None, model: str | None = None) -> LLMProvider:
    """Resolve provider: LLM_PROVIDER env var overrides settings.yaml default."""
    load_dotenv(override=False)
    env_provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    selected = env_provider or (provider_name or "mock").strip().lower()

    if selected == "mock":
        return MockProvider()
    if selected == "anthropic":
        return AnthropicProvider(model=model)
    if selected == "gemini":
        return GeminiProvider(model=os.getenv("GEMINI_MODEL") or None)
    if selected == "openai":
        return OpenAIProvider(model=os.getenv("OPENAI_MODEL") or None)
    raise ValueError(f"Unsupported LLM_PROVIDER: {selected!r} (expected mock|anthropic|gemini|openai)")
