"""Decides whether a price check is due right now.

GitHub Actions wakes the script every 30 minutes. The real schedule
lives in config.yaml, so the times can be changed without touching the
workflow file. A check runs once per scheduled time, even if GitHub's
timer is late (up to GRACE_HOURS).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
GRACE_HOURS = 3


def _parse_hhmm(text: str) -> tuple[int, int]:
    hh, mm = str(text).strip().split(":")
    hour, minute = int(hh), int(mm)
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError(f"Bad time '{text}', use HH:MM in 24-hour format")
    return hour, minute


def check_times(schedule: dict) -> list[tuple[int, int]]:
    """The IST times of day (hour, minute) when checks should run."""
    explicit = schedule.get("check_times") or []
    if explicit:
        return sorted({_parse_hhmm(t) for t in explicit})

    raw = schedule.get("checks_per_day")
    count = 4 if raw is None or raw == "" else int(raw)
    if not 1 <= count <= 24:
        raise ValueError("checks_per_day must be between 1 and 24")
    fh, fm = _parse_hhmm(schedule.get("first_check", "09:00"))
    lh, lm = _parse_hhmm(schedule.get("last_check", "21:00"))
    start = fh * 60 + fm
    end = lh * 60 + lm
    if end <= start:
        end += 24 * 60  # window runs past midnight
    if count == 1:
        minutes = [start]
    else:
        step = (end - start) / (count - 1)
        minutes = [round(start + i * step) for i in range(count)]
    return sorted({((m // 60) % 24, m % 60) for m in minutes})


def describe(schedule: dict) -> str:
    return ", ".join(f"{h:02d}:{m:02d}" for h, m in check_times(schedule)) + " IST"


def due_slot(now: datetime, schedule: dict, last_slot: str | None) -> str | None:
    """Return the slot id (e.g. '2026-12-21 09:00') to run now, or None."""
    now_ist = now.astimezone(IST)
    candidates = []
    for day_offset in (0, -1):
        day = (now_ist + timedelta(days=day_offset)).date()
        for hour, minute in check_times(schedule):
            slot = datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)
            if slot <= now_ist:
                candidates.append(slot)
    if not candidates:
        return None
    latest = max(candidates)
    if now_ist - latest > timedelta(hours=GRACE_HOURS):
        return None
    slot_id = latest.strftime("%Y-%m-%d %H:%M")
    return None if slot_id == last_slot else slot_id
