"""Relative-path configuration loader anchored to the company folder root."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def get_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_yaml(relative_path: str) -> dict[str, Any]:
    target = get_repo_root() / relative_path
    with target.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def load_settings() -> dict[str, Any]:
    return load_yaml("config/settings.yaml")


def load_risk_rules() -> dict[str, Any]:
    return load_yaml("config/risk_rules.yaml")


def load_pii_patterns() -> dict[str, Any]:
    return load_yaml("config/pii_patterns.yaml")
