"""Price history (CSV, shown on the dashboard) and alert memory (JSON)."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from notifier.config import ROOT
from notifier.schedule import IST

HISTORY_PATH = ROOT / "docs" / "data" / "history.csv"
STATE_PATH = ROOT / "data" / "state.json"
FIELDS = ["timestamp_utc", "timestamp_ist", "gold_inr_per_g", "silver_inr_per_g"]


def load_history(path: Path | None = None) -> list[dict]:
    path = path or HISTORY_PATH
    if not path.exists():
        return []
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                rows.append(
                    {
                        "time": datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00")),
                        "gold": float(row["gold_inr_per_g"]),
                        "silver": float(row["silver_inr_per_g"]),
                    }
                )
            except (KeyError, ValueError):
                continue
    rows.sort(key=lambda r: r["time"])
    return rows


def append_history(now: datetime, prices: dict, path: Path | None = None) -> None:
    path = path or HISTORY_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if new_file:
            writer.writerow(FIELDS)
        writer.writerow(
            [
                now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                now.astimezone(IST).strftime("%Y-%m-%d %H:%M"),
                f"{prices['gold']:.4f}",
                f"{prices['silver']:.4f}",
            ]
        )


def load_state(path: Path | None = None) -> dict:
    path = path or STATE_PATH
    if not path.exists():
        return {"last_slot": None, "alerts": {}}
    with open(path, encoding="utf-8") as fh:
        state = json.load(fh)
    state.setdefault("last_slot", None)
    state.setdefault("alerts", {})
    return state


def save_state(state: dict, path: Path | None = None) -> None:
    path = path or STATE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, sort_keys=True)
        fh.write("\n")
