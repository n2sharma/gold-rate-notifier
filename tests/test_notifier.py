from datetime import datetime, timedelta, timezone

import pytest

from notifier import alerts, schedule, storage
from notifier.alerts import Recipient, build_mail_plan, rupees
from notifier.config import DEFAULTS, load_config
from notifier.recipients import parse_rows

IST = schedule.IST


def cfg(**alert_overrides):
    import copy
    c = copy.deepcopy(DEFAULTS)
    for metal, values in alert_overrides.items():
        c["alerts"][metal].update(values)
    return c


def test_repo_config_loads():
    c = load_config()
    assert schedule.check_times(c["schedule"]) == [(9, 0), (13, 0), (17, 0), (21, 0)]


def test_checks_per_day_and_explicit_times():
    assert schedule.check_times({"checks_per_day": 1, "first_check": "10:00"}) == [(10, 0)]
    assert len(schedule.check_times({"checks_per_day": 24, "first_check": "00:00",
                                     "last_check": "23:00"})) == 24
    assert schedule.check_times({"check_times": ["20:30", "08:15"]}) == [(8, 15), (20, 30)]
    with pytest.raises(ValueError):
        schedule.check_times({"checks_per_day": 0})


def test_due_slot_runs_once_and_tolerates_late_timer():
    sched = {"checks_per_day": 4, "first_check": "09:00", "last_check": "21:00"}
    late = datetime(2026, 12, 21, 10, 40, tzinfo=IST)
    assert schedule.due_slot(late, sched, None) == "2026-12-21 09:00"
    assert schedule.due_slot(late, sched, "2026-12-21 09:00") is None
    # too late (more than 3 hours after) -> skip
    assert schedule.due_slot(datetime(2026, 12, 21, 12, 30, tzinfo=IST), sched, None) is None
    # just after midnight, yesterday's 21:00 slot is past the grace period
    assert schedule.due_slot(datetime(2026, 12, 22, 1, 0, tzinfo=IST), sched, None) is None
    assert schedule.due_slot(datetime(2026, 12, 21, 23, 0, tzinfo=IST), sched, "x") == "2026-12-21 21:00"


def test_rupees_indian_grouping():
    assert rupees(1234567) == "₹12,34,567"
    assert rupees(999) == "₹999.00"
    assert rupees(125000.4) == "₹1,25,000"
    assert rupees(127.2078) == "₹127.21"
    assert rupees(10843.0978) == "₹10,843"


def _run(prices, previous, history, people, config, state, now):
    return build_mail_plan(prices, previous, history, people, config, state, now)


def test_drop_since_last_check_with_cooldown():
    c = cfg(gold={"drop_percent_since_last_check": 1.0, "drop_percent_from_7_day_high": 0},
            silver={"drop_percent_since_last_check": 0, "drop_percent_from_7_day_high": 0})
    people = [Recipient("Mum", "mum@example.com")]
    state = {"alerts": {}}
    now = datetime(2026, 12, 21, 4, tzinfo=timezone.utc)
    prev = {"gold": 12000, "silver": 150, "time": now - timedelta(hours=4)}
    plan, general = _run({"gold": 11800, "silver": 150}, prev, [prev], people, c, state, now)
    assert len(general) == 1 and general[0].kind == "drop"
    assert plan[0][0].email == "mum@example.com"
    # Another drop 4 hours later is inside the 12h cooldown -> no email
    plan, _ = _run({"gold": 11600, "silver": 150}, {"gold": 11800, "silver": 150}, [prev],
                   people, c, state, now + timedelta(hours=4))
    assert plan == []
    # After the cooldown it can alert again
    plan, _ = _run({"gold": 11400, "silver": 150}, {"gold": 11600, "silver": 150}, [prev],
                   people, c, state, now + timedelta(hours=13))
    assert len(plan) == 1


def test_target_alert_only_once_until_price_recovers():
    c = cfg(gold={"target_price_per_gram": 12000, "drop_percent_since_last_check": 0,
                  "drop_percent_from_7_day_high": 0},
            silver={"drop_percent_since_last_check": 0, "drop_percent_from_7_day_high": 0})
    people = [Recipient("Dad", "dad@example.com")]
    state = {"alerts": {}}
    t = datetime(2026, 12, 21, tzinfo=timezone.utc)
    below, above = {"gold": 11900, "silver": 150}, {"gold": 12100, "silver": 150}
    assert len(_run(below, None, [], people, c, state, t)[0]) == 1
    assert _run(below, None, [], people, c, state, t + timedelta(days=1))[0] == []
    assert _run(above, None, [], people, c, state, t + timedelta(days=2))[0] == []
    assert len(_run(below, None, [], people, c, state, t + timedelta(days=3))[0]) == 1


def test_personal_targets_and_7_day_high():
    c = cfg(gold={"drop_percent_since_last_check": 0, "drop_percent_from_7_day_high": 3},
            silver={"drop_percent_since_last_check": 0, "drop_percent_from_7_day_high": 0})
    c["alerts"]["everyone_gets_general_alerts"] = False
    now = datetime(2026, 12, 21, tzinfo=timezone.utc)
    history = [{"time": now - timedelta(days=2), "gold": 12500, "silver": 150}]
    people = [Recipient("A", "a@example.com", {"silver": 160}),  # Rs per gram
              Recipient("B", "b@example.com", {"silver": 100})]
    plan, general = _run({"gold": 12000, "silver": 150}, history[-1], history, people, c,
                         {"alerts": {}}, now)
    assert [g.kind for g in general] == ["below_high"]
    assert [p.email for p, _ in plan] == ["a@example.com"]
    assert plan[0][1][0].kind == "target"
    # state must not contain email addresses (public repo)
    state = {"alerts": {}}
    _run({"gold": 12000, "silver": 150}, None, [], people, c, state, now)
    assert "a@example.com" not in str(state)


def test_parse_sheet_rows():
    rows = [
        ["Name", "Email", "Gold alert price (per gram)", "Silver alert price (per gram)"],
        ["Mum", "mum@example.com", "₹12,000", ""],
        ["", "", "", ""],
        ["Bad", "not-an-email", "", ""],
        ["Dup", "MUM@example.com", "", ""],
        ["Dad", "dad@example.com"],
    ]
    people = parse_rows(rows)
    assert [p.email for p in people] == ["mum@example.com", "dad@example.com"]
    assert people[0].targets == {"gold": 12000.0, "silver": 0.0}


def test_history_round_trip(tmp_path):
    path = tmp_path / "h.csv"
    now = datetime(2026, 12, 21, 3, 30, tzinfo=timezone.utc)
    storage.append_history(now, {"gold": 12000.5, "silver": 150.25}, path)
    storage.append_history(now + timedelta(hours=4), {"gold": 12010, "silver": 151}, path)
    rows = storage.load_history(path)
    assert len(rows) == 2 and rows[0]["gold"] == 12000.5
    assert path.read_text().splitlines()[1].split(",")[1] == "2026-12-21 09:00"


def test_main_dry_run_end_to_end(tmp_path, monkeypatch, capsys):
    from notifier import main as m
    monkeypatch.setattr(storage, "HISTORY_PATH", tmp_path / "history.csv")
    monkeypatch.setattr(storage, "STATE_PATH", tmp_path / "state.json")
    monkeypatch.setenv("EXTRA_RECIPIENTS", "me@example.com")
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    assert m.main(["--dry-run", "--force", "--fake-prices", "12000,150"]) == 0
    assert m.main(["--dry-run", "--force", "--fake-prices", "11000,150"]) == 0
    out = capsys.readouterr().out
    assert "Would send 1 email(s)" in out and "Gold fell" in out
    assert len(storage.load_history(tmp_path / "history.csv")) == 2


def test_gold_api_inr_and_usd_fallback(monkeypatch):
    from notifier import prices as pr
    oz = pr.GRAMS_PER_TROY_OUNCE

    def inr_ok(url, **kw):
        sym = "XAU" if "XAU" in url else "XAG"
        return {"currency": "INR", "price": (380000 if sym == "XAU" else 4800) }

    monkeypatch.setattr(pr, "_get_json", inr_ok)
    got = pr.fetch_prices({"prices": {"provider": "gold-api", "india_premium_percent": 0}})
    assert got["gold"] == pytest.approx(380000 / oz, rel=1e-6)

    def usd_only(url, **kw):
        if url.endswith("/INR"):
            raise RuntimeError("not supported")
        if "er-api" in url:
            return {"rates": {"INR": 90.0}}
        return {"currency": "USD", "price": 4000 if "XAU" in url else 50}

    monkeypatch.setattr(pr, "_get_json", usd_only)
    got = pr.fetch_prices({"prices": {"provider": "gold-api", "india_premium_percent": 10}})
    assert got["gold"] == pytest.approx(4000 * 90 / oz * 1.1, rel=1e-4)
    assert got["silver"] == pytest.approx(50 * 90 / oz * 1.1, rel=1e-4)
