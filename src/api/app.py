"""FastAPI service entrypoint for Swiggy Dispute & Policy Copilot."""
from __future__ import annotations

from fastapi import FastAPI

from src.config_loader import load_settings

app = FastAPI(title="Swiggy Dispute & Policy Copilot")


@app.get("/health")
def health() -> dict[str, str]:
    settings = load_settings()
    return {"status": "ok", "company": str(settings.get("company")), "retrieval_mode": str(settings.get("retrieval_mode"))}
