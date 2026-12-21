"""Alert rules and repeat-email protection.

Prices, targets and messages are all in rupees per 1 gram.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta

UNITS = {
    "gold": {"grams": 1, "label": "gram", "target_key": "target_price_per_gram"},
    "silver": {"grams": 1, "label": "gram", "target_key": "target_price_per_gram"},
}


def in_unit(metal: str, per_gram: float) -> float:
    return per_gram * UNITS[metal]["grams"]


def rupees(amount: float) -> str:
    """Indian digit grouping: ₹1,23,456. Small amounts keep paise: ₹127.21."""
    paise = abs(amount) < 1000
    whole = int(abs(amount) * 100 + 0.5) // 100 if paise else int(round(abs(amount)))
    sign = "-" if amount < 0 and (whole or paise) else ""
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups) + "," + tail
    if paise:
        s += f".{int(abs(amount) * 100 + 0.5) % 100:02d}"
    return f"{sign}₹{s}"


@dataclass
class Alert:
    metal: str
    kind: str  # "target", "drop", "below_high"
    message: str


@dataclass
class Recipient:
    name: str
    email: str
    targets: dict = field(default_factory=dict)  # metal -> price in display unit


def person_key(email: str) -> str:
    # The repo is public, so state never stores email addresses.
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()[:12]


def _cooled_down(state: dict, key: str, now: datetime, hours: float) -> bool:
    last = state["alerts"].get(key, {}).get("last_sent")
    if not last:
        return True
    return now - datetime.fromisoformat(last) >= timedelta(hours=hours)


def _mark_sent(state: dict, key: str, now: datetime) -> None:
    state["alerts"].setdefault(key, {})["last_sent"] = now.isoformat()


def _target_crossed(state: dict, key: str, below: bool, now: datetime) -> bool:
    """True only the first time the price goes below the target."""
    entry = state["alerts"].setdefault(key, {})
    was_below = entry.get("below", False)
    entry["below"] = below
    if below and not was_below:
        entry["last_sent"] = now.isoformat()
        return True
    return False


def general_alerts(prices, previous, history, config, state, now) -> list[Alert]:
    """Alerts from config.yaml that go to everyone."""
    rules = config["alerts"]
    cooldown = float(rules.get("cooldown_hours") or 0)
    out: list[Alert] = []
    week_ago = now - timedelta(days=7)
    for metal in ("gold", "silver"):
        r = rules.get(metal, {})
        unit = UNITS[metal]["label"]
        cur = in_unit(metal, prices[metal])

        target = float(r.get(UNITS[metal]["target_key"]) or 0)
        if target > 0:
            if _target_crossed(state, f"general:{metal}:target", cur < target, now):
                out.append(Alert(metal, "target",
                    f"{metal.title()} is now {rupees(cur)} per {unit}, below your target of {rupees(target)}."))

        drop_pct = float(r.get("drop_percent_since_last_check") or 0)
        if drop_pct > 0 and previous:
            prev = in_unit(metal, previous[metal])
            change = (prev - cur) / prev * 100
            key = f"general:{metal}:drop"
            if change >= drop_pct and _cooled_down(state, key, now, cooldown):
                _mark_sent(state, key, now)
                out.append(Alert(metal, "drop",
                    f"{metal.title()} fell {change:.2f}% since the last check: "
                    f"{rupees(prev)} to {rupees(cur)} per {unit}."))

        high_pct = float(r.get("drop_percent_from_7_day_high") or 0)
        recent = [in_unit(metal, h[metal]) for h in history if h["time"] >= week_ago]
        if high_pct > 0 and recent:
            high = max(recent + [cur])
            change = (high - cur) / high * 100
            key = f"general:{metal}:below_high"
            if change >= high_pct and _cooled_down(state, key, now, cooldown):
                _mark_sent(state, key, now)
                out.append(Alert(metal, "below_high",
                    f"{metal.title()} is {change:.2f}% below its 7-day high: "
                    f"{rupees(cur)} now vs {rupees(high)} per {unit}."))
    return out


def personal_alerts(person: Recipient, prices, state, now) -> list[Alert]:
    out: list[Alert] = []
    for metal, target in person.targets.items():
        if not target or target <= 0:
            continue
        cur = in_unit(metal, prices[metal])
        key = f"person:{person_key(person.email)}:{metal}:target"
        if _target_crossed(state, key, cur < target, now):
            out.append(Alert(metal, "target",
                f"{metal.title()} is now {rupees(cur)} per {UNITS[metal]['label']}, "
                f"below your personal target of {rupees(target)}."))
    return out


def build_mail_plan(prices, previous, history, recipients, config, state, now):
    """Returns [(Recipient, [Alert, ...]), ...] for people with something to hear."""
    general = general_alerts(prices, previous, history, config, state, now)
    everyone = bool(config["alerts"].get("everyone_gets_general_alerts", True))
    plan = []
    for person in recipients:
        alerts = (list(general) if everyone else []) + personal_alerts(person, prices, state, now)
        if alerts:
            plan.append((person, alerts))
    return plan, general
