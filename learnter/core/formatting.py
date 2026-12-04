"""Text helpers shared by every interface: durations, parsing, Polish plurals."""

from __future__ import annotations

import re
from datetime import date, timedelta


def format_duration(seconds: float) -> str:
    """1h 05m / 25m / 40s: a short human readable duration."""
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m"
    return f"{secs}s"


def format_clock(seconds: float) -> str:
    """Countdown clock: 24:59 or 1:05:00."""
    mins, secs = divmod(int(seconds), 60)
    hours, mins = divmod(mins, 60)
    return f"{hours}:{mins:02d}:{secs:02d}" if hours else f"{mins:02d}:{secs:02d}"


def parse_minutes(text: str) -> float | None:
    """
    Turn a duration typed by the user into minutes.

    Accepted forms: "25", "25m", "1h", "1h30", "1h 30m", "1:30", "90 min".
    Returns None when the text cannot be understood.
    """
    text = text.strip().lower().replace(",", ".")
    if not text:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return float(text)
    match = re.fullmatch(r"(\d+):(\d{1,2})", text)
    if match:
        return int(match[1]) * 60 + int(match[2])
    match = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h)?\s*(?:(\d+(?:\.\d+)?)\s*(?:m|min)?)?", text)
    if match and (match[1] or match[2]):
        return float(match[1] or 0) * 60 + float(match[2] or 0)
    return None


def plural(count: int, one: str, few: str, many: str) -> str:
    """
    Polish plural: plural(n, "sesja", "sesje", "sesji").

    1 -> one ("1 sesja"); 2-4, 22-24, 32-34... -> few ("3 sesje");
    everything else, including 0 and 12-14 -> many ("5 sesji", "12 sesji").
    """
    if count == 1:
        word = one
    elif count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        word = few
    else:
        word = many
    return f"{count} {word}"


def days_pl(count: int) -> str:
    return plural(count, "dzień", "dni", "dni")


def sessions_pl(count: int) -> str:
    return plural(count, "sesja", "sesje", "sesji")


RELATIVE_DAYS = {"dziś": 0, "dzis": 0, "dzisiaj": 0, "jutro": 1, "pojutrze": 2}


def parse_due(text: str, today: date) -> date | None:
    """
    Turn a due date typed by the user into a date.

    Accepted forms: "2026-12-10", "10.12", "10.12.2026", "dziś"/"dzisiaj",
    "jutro", "pojutrze" and "+3" (in 3 days). A day and month without a year
    means the next such day from today. Returns None for anything else,
    including impossible dates such as 31.02.
    """
    text = text.strip().lower()
    try:
        if text in RELATIVE_DAYS:
            return today + timedelta(days=RELATIVE_DAYS[text])
        if match := re.fullmatch(r"\+(\d{1,4})", text):
            return today + timedelta(days=int(match[1]))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return date.fromisoformat(text)
        if match := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text):
            return date(int(match[3]), int(match[2]), int(match[1]))
        if match := re.fullmatch(r"(\d{1,2})\.(\d{1,2})", text):
            day, month = int(match[1]), int(match[2])
            due = date(today.year, month, day)
            return due if due >= today else date(today.year + 1, month, day)
    except ValueError:
        return None  # impossible date, e.g. 31.02
    return None


def format_due(due: date, today: date) -> str:
    """'dziś', 'jutro', 'za 5 dni' or 'po terminie 2 dni'."""
    days = (due - today).days
    if days == 0:
        return "dziś"
    if days == 1:
        return "jutro"
    if days > 1:
        return f"za {days_pl(days)}"
    return f"po terminie {days_pl(-days)}"


def format_due_text(due: str, today: date) -> str:
    """format_due for a stored "YYYY-MM-DD"; a hand-edited odd value is shown as it is."""
    try:
        return format_due(date.fromisoformat(due), today)
    except ValueError:
        return due
