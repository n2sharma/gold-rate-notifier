"""Entry point:  python -m notifier [--dry-run] [--force] [--test-email]"""
from __future__ import annotations

import argparse
import copy
import os
import sys
from datetime import datetime, timezone

from notifier import storage
from notifier.alerts import Alert, in_unit, rupees, build_mail_plan
from notifier.config import load_config
from notifier.emailer import build_message, send_all
from notifier.prices import fetch_prices
from notifier.recipients import load_recipients
from notifier.schedule import IST, describe, due_slot


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


def _summary(lines: list[str]) -> None:
    for line in lines:
        print(line)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


def parse_args(argv):
    p = argparse.ArgumentParser(description="Gold & silver price alerts")
    p.add_argument("--dry-run", action="store_true", help="do everything but send emails")
    p.add_argument("--force", action="store_true", help="check now, ignoring the schedule")
    p.add_argument("--test-email", action="store_true",
                   help="send a 'setup works' email to everyone in the sheet, then stop")
    p.add_argument("--fake-prices", metavar="GOLD,SILVER",
                   help="use these Rs-per-gram prices instead of calling the price API (for testing)")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    config = load_config()
    dry_run = args.dry_run or _flag("DRY_RUN") or bool(config.get("dry_run"))
    force = args.force or _flag("FORCE_CHECK") or args.test_email
    test_email = args.test_email or _flag("TEST_EMAIL")
    now = datetime.now(timezone.utc)
    when_ist = now.astimezone(IST).strftime("%d %b %Y, %I:%M %p")

    state = storage.load_state()
    slot = due_slot(now, config["schedule"], state.get("last_slot"))
    if not slot and not force:
        print(f"No check due now. Schedule: {describe(config['schedule'])}")
        return 0

    if args.fake_prices:
        gold, silver = (float(x) for x in args.fake_prices.split(","))
        prices = {"gold": gold, "silver": silver}
    else:
        prices = fetch_prices(config)

    report = [
        f"## Price check {when_ist} IST" + (" (DRY RUN, no emails sent)" if dry_run else ""),
        f"- Gold: {rupees(in_unit('gold', prices['gold']))} per 10 g",
        f"- Silver: {rupees(in_unit('silver', prices['silver']))} per kg",
        f"- Schedule: {describe(config['schedule'])}",
    ]

    recipients = load_recipients()
    report.append(f"- People on the alert list: {len(recipients)}")
    sender = os.environ.get("GMAIL_ADDRESS", "alerts@example.com")

    if test_email:
        alert = Alert("gold", "test", "Setup test: your gold & silver alerts are working. "
                      "You will get emails like this when prices drop.")
        msgs = [build_message(p, [alert], prices, config, sender, when_ist) for p in recipients]
        return _deliver(msgs, dry_run, report)

    history = storage.load_history()
    previous = history[-1] if history else None
    original_state = copy.deepcopy(state)
    plan, general = build_mail_plan(prices, previous, history, recipients, config, state, now)

    report.append(f"- General alerts triggered: {len(general)}. Emails to send: {len(plan)}")
    for a in general:
        report.append(f"  - {a.message}")

    msgs = [build_message(person, alerts, prices, config, sender, when_ist) for person, alerts in plan]
    status = _deliver(msgs, dry_run, report)

    storage.append_history(now, prices)
    # In a dry run, or if every email failed, don't remember alerts as sent.
    keep = state if (not dry_run and status == 0) else original_state
    if slot and not force:
        # Only scheduled runs use up a time slot; manual runs never skip a scheduled check.
        keep["last_slot"] = slot
    storage.save_state(keep)
    return status


def _deliver(msgs, dry_run, report) -> int:
    if not msgs:
        report.append("- No emails to send.")
        _summary(report)
        return 0
    if dry_run:
        report.append(f"- Would send {len(msgs)} email(s):")
        for m in msgs:
            report.append(f"  - To {m['To']}: {m['Subject']}")
        _summary(report)
        for m in msgs:
            print("\n" + "-" * 60)
            print(m.get_body(("plain",)).get_content())
        return 0
    errors = send_all(msgs)
    report.append(f"- Emails sent: {len(msgs) - len(errors)} of {len(msgs)}")
    report += [f"  - FAILED {e}" for e in errors]
    _summary(report)
    return 1 if errors and len(errors) == len(msgs) else 0
