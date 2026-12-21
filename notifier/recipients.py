"""Reads the family list from a Google Sheet.

Sheet layout (first tab, first row is the header):

    Name | Email | Gold alert price (per gram) | Silver alert price (per gram)

Only Email is required. Header names are matched loosely, so
"E-mail" or "Gold target" also work. Empty rows are skipped.
"""
from __future__ import annotations

import json
import os
import re

from notifier.alerts import Recipient

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _sheet_id(value: str) -> str:
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9_-]+)", value)
    return match.group(1) if match else value.strip()


def _number(text: str) -> float:
    cleaned = re.sub(r"[^0-9.]", "", str(text or ""))
    try:
        return float(cleaned) if cleaned else 0.0
    except ValueError:
        return 0.0


def _find_col(header: list[str], *words: str) -> int | None:
    for i, cell in enumerate(header):
        name = cell.strip().lower()
        if any(w in name for w in words):
            return i
    return None


def parse_rows(rows: list[list[str]]) -> list[Recipient]:
    if not rows:
        return []
    header = rows[0]
    c_email = _find_col(header, "email", "e-mail", "mail")
    if c_email is None:
        raise ValueError("The sheet's first row needs an 'Email' column")
    c_name = _find_col(header, "name")
    c_gold = _find_col(header, "gold")
    c_silver = _find_col(header, "silver")

    def cell(row, col):
        return row[col].strip() if col is not None and col < len(row) else ""

    people, seen = [], set()
    for row in rows[1:]:
        email = cell(row, c_email)
        if not EMAIL_RE.match(email) or email.lower() in seen:
            continue
        seen.add(email.lower())
        people.append(
            Recipient(
                name=cell(row, c_name) or email.split("@")[0],
                email=email,
                targets={"gold": _number(cell(row, c_gold)), "silver": _number(cell(row, c_silver))},
            )
        )
    return people


def load_from_sheet() -> list[Recipient]:
    creds_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    sheet = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if not creds_json or not sheet:
        return []
    import gspread  # imported here so tests don't need it

    client = gspread.service_account_from_dict(json.loads(creds_json))
    rows = client.open_by_key(_sheet_id(sheet)).sheet1.get_all_values()
    return parse_rows(rows)


def load_extra() -> list[Recipient]:
    """Optional EXTRA_RECIPIENTS secret: comma-separated emails."""
    raw = os.environ.get("EXTRA_RECIPIENTS", "")
    return [Recipient(name=e.split("@")[0], email=e) for e in
            (x.strip() for x in raw.split(",")) if EMAIL_RE.match(e)]


def load_recipients() -> list[Recipient]:
    people = load_from_sheet()
    known = {p.email.lower() for p in people}
    people += [p for p in load_extra() if p.email.lower() not in known]
    return people
