"""Builds and sends alert emails through Gmail."""
from __future__ import annotations

import html
import os
import smtplib
import ssl
from email.message import EmailMessage

from notifier.alerts import in_unit, rupees


def _price_lines(prices: dict) -> list[str]:
    return [
        f"Gold: {rupees(in_unit('gold', prices['gold']))} per 10 g ({rupees(prices['gold'])} per g)",
        f"Silver: {rupees(in_unit('silver', prices['silver']))} per kg ({rupees(prices['silver'] * 10)} per 10 g)",
    ]


def build_message(person, alerts, prices, config, sender, when_ist: str) -> EmailMessage:
    metals = sorted({a.metal.title() for a in alerts})
    subject = f"{config['email']['subject_prefix']}: {' and '.join(metals)} price dropped"
    dashboard = (config["email"].get("dashboard_url") or "").strip()

    text = [f"Hi {person.name},", ""]
    text += [f"- {a.message}" for a in alerts]
    text += ["", f"Prices at {when_ist} IST:"] + [f"  {l}" for l in _price_lines(prices)]
    if dashboard:
        text += ["", f"See the charts: {dashboard}"]
    text += ["", "This is an automatic email from the family gold & silver price tracker."]

    items = "".join(f"<li>{html.escape(a.message)}</li>" for a in alerts)
    rows = "".join(f"<li>{html.escape(l)}</li>" for l in _price_lines(prices))
    link = (f'<p><a href="{html.escape(dashboard)}">Open the price dashboard</a></p>'
            if dashboard else "")
    body_html = f"""<html><body style="font-family:Arial,sans-serif;font-size:15px;color:#191919">
<p>Hi {html.escape(person.name)},</p>
<ul>{items}</ul>
<p><b>Prices at {html.escape(when_ist)} IST</b></p><ul>{rows}</ul>
{link}
<p style="color:#666666;font-size:12px">This is an automatic email from the family gold &amp; silver price tracker.</p>
</body></html>"""

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Gold & Silver Alerts <{sender}>"
    msg["To"] = person.email
    msg.set_content("\n".join(text))
    msg.add_alternative(body_html, subtype="html")
    return msg


def send_all(messages: list[EmailMessage]) -> list[str]:
    """Sends through Gmail. Returns a list of error strings (empty = all sent)."""
    if not messages:
        return []
    user = os.environ.get("GMAIL_ADDRESS", "").strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not user or not password:
        return ["GMAIL_ADDRESS or GMAIL_APP_PASSWORD secret is missing"]
    errors = []
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(),
                              timeout=30) as smtp:
            smtp.login(user, password)
            for msg in messages:
                try:
                    smtp.send_message(msg)
                except smtplib.SMTPException as exc:
                    errors.append(f"{msg['To']}: {exc}")
    except (smtplib.SMTPException, OSError) as exc:
        return [f"Could not log in to Gmail ({exc}). Check GMAIL_ADDRESS and GMAIL_APP_PASSWORD."]
    return errors
