"""Loads config.yaml and fills in defaults."""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"

DEFAULTS = {
    "schedule": {
        "checks_per_day": 4,
        "first_check": "09:00",
        "last_check": "21:00",
        "check_times": [],
    },
    "alerts": {
        "gold": {
            "target_price_per_gram": 0,
            "drop_percent_since_last_check": 1.0,
            "drop_percent_from_7_day_high": 3.0,
        },
        "silver": {
            "target_price_per_gram": 0,
            "drop_percent_since_last_check": 1.5,
            "drop_percent_from_7_day_high": 4.0,
        },
        "cooldown_hours": 12,
        "everyone_gets_general_alerts": True,
    },
    "prices": {"provider": "gold-api", "india_premium_percent": 0},
    "email": {"subject_prefix": "Gold/Silver alert", "dashboard_url": ""},
    "dry_run": False,
}


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        elif value is not None:
            out[key] = value
    return out


def load_config(path: Path | str = CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    return _merge(DEFAULTS, raw)
