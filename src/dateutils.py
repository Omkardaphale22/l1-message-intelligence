"""
Deterministic date/time helpers for L2 messages.

Only two kinds of resolution happen here, and both are computed from data
we already have (never invented):
  1. Relative day words ("today", "tomorrow") are resolved against the
     *sending message's own timestamp* - a fixed, known value - not a
     guessed "current date".
  2. "10 AM" / "3:30 PM" style times are converted to 24-hour HH:MM so they
     compare consistently with the rest of the pipeline's ISO-style times.

Anything not covered by these two deterministic transforms (e.g. "Friday
afternoon", "next week") is deliberately left unresolved (None) rather than
guessed, per the assignment's "do not invent missing information" rule.
"""

import re
from datetime import datetime, timedelta
from typing import Optional

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TIME_24H_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
TIME_AMPM_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(AM|PM)\b", re.IGNORECASE)


def _message_date(timestamp: str) -> Optional[datetime]:
    try:
        return datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def resolve_date(text: str, message_timestamp: str) -> Optional[str]:
    """Return an ISO date string found or deterministically resolvable in
    `text`, else None. Never guesses beyond "today"/"tomorrow"."""
    m = DATE_RE.search(text)
    if m:
        return m.group(0)

    base = _message_date(message_timestamp)
    if base is None:
        return None
    lowered = text.lower()
    if "tomorrow" in lowered:
        return (base + timedelta(days=1)).strftime("%Y-%m-%d")
    if "today" in lowered:
        return base.strftime("%Y-%m-%d")
    return None


def resolve_time(text: str) -> Optional[str]:
    """Return an HH:MM 24-hour time found in `text`, else None."""
    m = TIME_24H_RE.search(text)
    if m:
        return m.group(0)
    m = TIME_AMPM_RE.search(text)
    if m:
        hour = int(m.group(1)) % 12
        minute = int(m.group(2) or 0)
        if m.group(3).upper() == "PM":
            hour += 12
        return f"{hour:02d}:{minute:02d}"
    return None
