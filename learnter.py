#!/usr/bin/env python3
"""
Learnter: a Forest-style study timer for the terminal.

Pick a subject, start a countdown, stay focused. Every finished session is
saved to ``study_log.json`` (date, subject, duration). You can then look at
total time per subject and at a GitHub-style heatmap of your study days.

Only the Python standard library is used, so there is nothing to install:

    python learnter.py
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

DATA_FILE = Path(__file__).with_name("study_log.json")
DATA_VERSION = 1
DEFAULT_SUBJECTS = ["Math", "Programming", "English"]
DEFAULT_MINUTES = 25            # a classic Pomodoro
MAX_MINUTES = 12 * 60           # sanity limit for one session
MIN_SAVED_SECONDS = 60          # interrupted sessions shorter than this are dropped

# Heatmap levels: minutes studied on a day -> intensity level 0..4.
# A day with 0 minutes is level 0; the thresholds are the lower bounds.
HEATMAP_THRESHOLDS = [0, 30, 60, 120]   # level 1: under 30 min, 2: 30-59, 3: 60-119, 4: 120+
HEATMAP_COLORS = [236, 22, 28, 34, 46]  # 256-colour codes, dark grey to bright green
HEATMAP_PLAIN = ["·", "░", "▒", "▓", "█"]  # used when colours are off


# --------------------------------------------------------------------------- #
# Small terminal helpers
# --------------------------------------------------------------------------- #

# Box and block characters need UTF-8 even when output is piped on Windows.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def enable_ansi() -> bool:
    """Turn on ANSI colour codes where possible and say whether to use them."""
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if os.name == "nt":
        # Calling `os.system("")` once switches the Windows console into
        # VT mode, so escape codes are rendered instead of printed.
        os.system("")
    return True


USE_COLOR = enable_ansi()


def color(text: str, code: str) -> str:
    """Wrap text in an ANSI SGR code (only when colours are enabled)."""
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def bold(text: str) -> str:
    return color(text, "1")


def dim(text: str) -> str:
    return color(text, "2")


def green(text: str) -> str:
    return color(text, "32")


def red(text: str) -> str:
    return color(text, "31")


def plural(count: int, word: str) -> str:
    """plural(1, "day") -> "1 day", plural(3, "day") -> "3 days"."""
    return f"{count} {word}" + ("" if count == 1 else "s")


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


def ask(prompt: str) -> str:
    """input() that treats Ctrl+D / closed stdin like an empty answer."""
    try:
        return input(prompt).strip()
    except EOFError:
        print()
        return ""


def confirm(prompt: str, default: bool = True) -> bool:
    """Ask a yes/no question; Enter picks the default."""
    hint = "[Y/n]" if default else "[y/N]"
    while True:
        answer = ask(f"{prompt} {hint} ").lower()
        if not answer:
            return default
        if answer in ("y", "yes", "t", "tak"):
            return True
        if answer in ("n", "no", "nie"):
            return False
        print(red("  Please answer y or n."))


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


# --------------------------------------------------------------------------- #
# Data model and storage
# --------------------------------------------------------------------------- #

@dataclass
class Session:
    """One study session as stored in the JSON file."""
    date: str                # local day the session started, "YYYY-MM-DD"
    start: str               # local start time, ISO format "YYYY-MM-DDTHH:MM:SS"
    subject: str
    duration_seconds: int    # time actually studied
    planned_seconds: int     # length of the countdown that was set
    completed: bool          # True when the countdown reached zero


class StudyLog:
    """Loads, holds and saves subjects and sessions (``study_log.json``)."""

    def __init__(self, path: Path = DATA_FILE):
        self.path = path
        self.subjects: list[str] = []
        self.sessions: list[Session] = []
        self.load()

    # -- persistence -------------------------------------------------------- #

    def load(self) -> None:
        """Read the file. A missing file starts fresh; a broken one is backed up."""
        if not self.path.exists():
            self.subjects = list(DEFAULT_SUBJECTS)
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.subjects = [str(s) for s in raw.get("subjects", [])]
            self.sessions = [self._session_from_dict(item) for item in raw.get("sessions", [])]
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
            backup = self.path.with_suffix(f".broken-{datetime.now():%Y%m%d-%H%M%S}.json")
            try:
                self.path.replace(backup)
                where = f"It was moved to {backup.name}"
            except OSError:
                where = "It could not be moved aside"
            print(red(f"! Could not read {self.path.name} ({error}). {where}; starting fresh."))
            self.subjects = list(DEFAULT_SUBJECTS)
            self.sessions = []
        # Subjects used in sessions but missing from the list are added back.
        for session in self.sessions:
            if self.find_subject(session.subject) is None:
                self.subjects.append(session.subject)

    @staticmethod
    def _session_from_dict(item: dict) -> Session:
        """Build a Session, tolerating older or hand-edited entries."""
        start = str(item.get("start") or f"{item['date']}T00:00:00")
        duration = int(item["duration_seconds"])
        return Session(
            date=str(item.get("date") or start[:10]),
            start=start,
            subject=str(item["subject"]),
            duration_seconds=duration,
            planned_seconds=int(item.get("planned_seconds", duration)),
            completed=bool(item.get("completed", True)),
        )

    def save(self) -> None:
        """Write atomically: a crash mid-write never leaves a half-written file."""
        data = {
            "version": DATA_VERSION,
            "subjects": self.subjects,
            "sessions": [asdict(s) for s in self.sessions],
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    # -- subjects ----------------------------------------------------------- #

    def find_subject(self, name: str) -> str | None:
        """Return the stored subject matching ``name`` regardless of case."""
        wanted = name.strip().casefold()
        return next((s for s in self.subjects if s.casefold() == wanted), None)

    def add_subject(self, name: str) -> str:
        name = " ".join(name.split())  # collapse stray spaces
        existing = self.find_subject(name)
        if existing:
            return existing
        self.subjects.append(name)
        self.save()
        return name

    def remove_subject(self, name: str) -> None:
        """Remove from the pick list. Past sessions keep their subject name."""
        self.subjects = [s for s in self.subjects if s != name]
        self.save()

    # -- sessions ----------------------------------------------------------- #

    def add_session(self, session: Session) -> None:
        self.sessions.append(session)
        self.save()

    def seconds_by_subject(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for s in self.sessions:
            totals[s.subject] = totals.get(s.subject, 0) + s.duration_seconds
        return totals

    def seconds_by_day(self, subject: str | None = None) -> dict[date, int]:
        totals: dict[date, int] = {}
        for s in self.sessions:
            if subject and s.subject != subject:
                continue
            try:
                day = date.fromisoformat(s.date)
            except ValueError:
                continue  # skip a hand-edited entry with a broken date
            totals[day] = totals.get(day, 0) + s.duration_seconds
        return totals


# --------------------------------------------------------------------------- #
# Choosing a subject
# --------------------------------------------------------------------------- #

def choose_subject(log: StudyLog, allow_all: bool = False) -> str | None:
    """
    Let the user pick a subject by number or by name, or type a new one.

    Typos are caught with a "did you mean" suggestion. Returns None when the
    user cancels (empty input). With ``allow_all`` a "0" means all subjects
    and returns the empty string.
    """
    while True:
        print()
        if allow_all:
            print(f"  {bold('0')}  All subjects")
        for number, subject in enumerate(log.subjects, start=1):
            print(f"  {bold(str(number))}  {subject}")
        hint = "number or name" + ("" if allow_all else ", or a new subject")
        answer = ask(f"\nSubject ({hint}; Enter to cancel): ")
        if not answer:
            return None

        if answer.isdigit():
            index = int(answer)
            if allow_all and index == 0:
                return ""
            if 1 <= index <= len(log.subjects):
                return log.subjects[index - 1]
            print(red(f"  There is no subject number {index}."))
            continue

        existing = log.find_subject(answer)
        if existing:
            return existing

        suggestion = difflib.get_close_matches(
            answer.casefold(), [s.casefold() for s in log.subjects], n=1, cutoff=0.6
        )
        if suggestion:
            match = log.find_subject(suggestion[0])
            if confirm(f"  Did you mean {bold(match)}?"):
                return match
        if allow_all:
            print(red(f"  No subject called '{answer}'."))
            continue
        if confirm(f"  Add '{answer}' as a new subject?"):
            return log.add_subject(answer)


# --------------------------------------------------------------------------- #
# The timer
# --------------------------------------------------------------------------- #

def ask_minutes() -> float | None:
    """Ask for the session length; Enter takes the default."""
    while True:
        answer = ask(f"Minutes to focus (Enter = {DEFAULT_MINUTES}, e.g. 45, 1h30): ")
        if not answer:
            return DEFAULT_MINUTES
        if answer.lower() in ("q", "quit", "cancel"):
            return None
        minutes = parse_minutes(answer)
        if minutes is None:
            print(red("  I did not understand that. Try 25, 45m, 1h or 1:30."))
        elif not 1 <= minutes <= MAX_MINUTES:
            print(red(f"  Pick something between 1 and {MAX_MINUTES} minutes."))
        else:
            return minutes


def tree_stage(progress: float) -> str:
    """A tiny growing plant, Forest style."""
    stages = [".", ",", "ɩ", "ψ", "🌲"] if USE_COLOR else [".", ",", "i", "Y", "T"]
    return stages[min(int(progress * len(stages)), len(stages) - 1)]


def run_countdown(subject: str, total_seconds: int) -> tuple[int, bool]:
    """
    Show a live countdown. Ctrl+C stops early.

    Returns (seconds studied, whether the countdown finished).
    """
    print(f"\nFocusing on {bold(subject)} for {format_duration(total_seconds)}. "
          f"{dim('Press Ctrl+C to give up early.')}\n")
    start = time.monotonic()
    bar_width = 30
    try:
        while True:
            elapsed = time.monotonic() - start
            remaining = max(0.0, total_seconds - elapsed)
            progress = min(1.0, elapsed / total_seconds)
            filled = int(progress * bar_width)
            bar = green("█" * filled) + dim("░" * (bar_width - filled))
            mins, secs = divmod(int(remaining + 0.999), 60)
            hours, mins = divmod(mins, 60)
            clock = f"{hours}:{mins:02d}:{secs:02d}" if hours else f"{mins:02d}:{secs:02d}"
            line = f"  {tree_stage(progress)}  {bold(clock)}  {bar} {int(progress * 100):3d}%"
            sys.stdout.write("\r" + line + "   ")
            sys.stdout.flush()
            if remaining <= 0:
                break
            # Sleep until the next whole second so the clock ticks evenly.
            time.sleep(min(remaining, 1 - (elapsed % 1) or 1))
    except KeyboardInterrupt:
        elapsed = time.monotonic() - start
        print()
        return int(elapsed), False
    print("\a")  # terminal bell
    return total_seconds, True


def start_session(log: StudyLog) -> None:
    """Pick subject and length, run the timer and save the result."""
    subject = choose_subject(log)
    if subject is None:
        return
    minutes = ask_minutes()
    if minutes is None:
        return
    planned = int(minutes * 60)
    started = datetime.now()
    studied, completed = run_countdown(subject, planned)

    if completed:
        print(green(f"🌳 Done! {format_duration(studied)} of {subject}. Your tree has grown.")
              if USE_COLOR else f"Done! {format_duration(studied)} of {subject}.")
    else:
        print(red(f"Stopped after {format_duration(studied)}."))
        if studied < MIN_SAVED_SECONDS:
            print(dim("  Less than a minute, so nothing was saved."))
            return
        if not confirm(f"  Save the {format_duration(studied)} you studied?"):
            print(dim("  Not saved."))
            return

    log.add_session(Session(
        date=started.date().isoformat(),
        start=started.isoformat(timespec="seconds"),
        subject=subject,
        duration_seconds=studied,
        planned_seconds=planned,
        completed=completed,
    ))
    today = log.seconds_by_day().get(date.today(), 0)
    print(f"  Saved. Today so far: {bold(format_duration(today))}.")


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #

def show_stats(log: StudyLog) -> None:
    """Total time per subject, with a bar and share of all study time."""
    totals = log.seconds_by_subject()
    if not totals:
        print(dim("\nNo sessions yet. Start one from the menu."))
        return

    counts: dict[str, int] = {}
    for s in log.sessions:
        counts[s.subject] = counts.get(s.subject, 0) + 1

    grand_total = sum(totals.values())
    longest = max(totals.values())
    name_width = max(len(name) for name in totals)
    bar_width = 25

    print(bold("\nTime per subject"))
    for subject, seconds in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
        length = max(1, round(seconds / longest * bar_width))
        bar = green("█" * length) + " " * (bar_width - length)  # pad outside the colour codes
        share = seconds / grand_total * 100
        sessions = plural(counts[subject], "session")
        print(f"  {subject:<{name_width}}  {format_duration(seconds):>8}  "
              f"{bar} {share:4.0f}%  {dim(sessions)}")

    by_day = log.seconds_by_day()
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    this_week = sum(v for d, v in by_day.items() if week_start <= d <= today)
    print(f"\n  Total: {bold(format_duration(grand_total))} in {plural(len(log.sessions), 'session')}"
          f"   Today: {format_duration(by_day.get(today, 0))}"
          f"   This week: {format_duration(this_week)}")


# --------------------------------------------------------------------------- #
# Heatmap
# --------------------------------------------------------------------------- #

def heat_level(seconds: int) -> int:
    """Map a day's study time to an intensity level 0..4."""
    if seconds <= 0:
        return 0
    minutes = seconds / 60
    # Any study at all counts as level 1, even a few seconds.
    return max(1, sum(1 for threshold in HEATMAP_THRESHOLDS if minutes >= threshold))


def heat_cell(level: int) -> str:
    if USE_COLOR:
        return f"\033[38;5;{HEATMAP_COLORS[level]}m■\033[0m"
    return HEATMAP_PLAIN[level]


def streaks(by_day: dict[date, int], today: date) -> tuple[int, int]:
    """(current streak, longest streak) in days with any study time."""
    days = sorted(d for d, v in by_day.items() if v > 0)
    longest = run = 0
    previous = None
    for d in days:
        run = run + 1 if previous and d - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = d
    # The current streak may end yesterday: today is not over yet.
    current = 0
    cursor = today if by_day.get(today, 0) > 0 else today - timedelta(days=1)
    while by_day.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    return current, longest


def render_heatmap(by_day: dict[date, int], today: date, weeks: int) -> list[str]:
    """
    Build the heatmap lines: one column per week, one row per weekday
    (Monday on top), oldest week on the left, like GitHub's contribution graph.
    """
    this_monday = today - timedelta(days=today.weekday())
    first_monday = this_monday - timedelta(weeks=weeks - 1)
    label_width = 4

    # Month labels: put the month name above the first week that starts in it.
    month_row = [" "] * (weeks * 2)
    last_month = None
    for week in range(weeks):
        monday = first_monday + timedelta(weeks=week)
        if monday.month != last_month:
            name = monday.strftime("%b")
            col = week * 2
            if col + len(name) <= len(month_row) and all(c == " " for c in month_row[max(0, col - 1):col + len(name)]):
                month_row[col:col + len(name)] = name
            last_month = monday.month
    lines = [" " * label_width + "".join(month_row).rstrip()]

    day_labels = ["Mon", "", "Wed", "", "Fri", "", "Sun"]
    for weekday in range(7):
        cells = []
        for week in range(weeks):
            day = first_monday + timedelta(weeks=week, days=weekday)
            cells.append(" " if day > today else heat_cell(heat_level(by_day.get(day, 0))))
        lines.append(f"{day_labels[weekday]:<{label_width}}" + " ".join(cells))

    legend = " ".join(heat_cell(level) for level in range(5))
    lines.append("")
    lines.append(" " * label_width + f"Less {legend} More   "
                 + dim("(0, <30m, <1h, <2h, 2h+ per day)"))
    return lines


def show_heatmap(log: StudyLog) -> None:
    """Ask for an optional subject filter and print the yearly heatmap."""
    subject = ""
    if len(log.subjects) > 1 and confirm("Show one subject only?", default=False):
        subject = choose_subject(log, allow_all=True) or ""

    by_day = log.seconds_by_day(subject or None)
    today = date.today()
    # One week = 2 characters; fit the terminal, but never more than a year.
    columns = shutil.get_terminal_size((100, 24)).columns
    weeks = max(4, min(53, (columns - 6) // 2))

    title = f"Study time, last {weeks} weeks" + (f": {subject}" if subject else "")
    print("\n" + bold(title) + "\n")
    print("\n".join(render_heatmap(by_day, today, weeks)))

    first_day = today - timedelta(days=today.weekday(), weeks=weeks - 1)
    in_range = sum(v for d, v in by_day.items() if first_day <= d <= today)
    active = sum(1 for d, v in by_day.items() if first_day <= d <= today and v > 0)
    current, longest = streaks(by_day, today)
    print(f"\n  {bold(format_duration(in_range))} over {plural(active, 'day')}"
          f"   Current streak: {plural(current, 'day')}"
          f"   Longest streak: {plural(longest, 'day')}")


# --------------------------------------------------------------------------- #
# Managing subjects
# --------------------------------------------------------------------------- #

def manage_subjects(log: StudyLog) -> None:
    while True:
        print(bold("\nSubjects: ") + (", ".join(log.subjects) or dim("none")))
        print("  1  Add a subject\n  2  Remove a subject\n  0  Back")
        choice = ask("> ")
        if choice in ("", "0"):
            return
        if choice == "1":
            name = ask("New subject name: ")
            if name:
                existing = log.find_subject(name)
                added = log.add_subject(name)
                print(dim(f"  '{added}' already exists.") if existing else green(f"  Added '{added}'."))
        elif choice == "2":
            name = choose_subject(log, allow_all=False) if log.subjects else None
            if name and confirm(f"  Remove '{name}' from the list? Past sessions are kept.", default=False):
                log.remove_subject(name)
                print(green(f"  Removed '{name}'."))
        else:
            print(red("  Pick 1, 2 or 0."))


# --------------------------------------------------------------------------- #
# Main menu
# --------------------------------------------------------------------------- #

MENU = [
    ("1", "Start a study session", start_session),
    ("2", "Statistics per subject", show_stats),
    ("3", "Heatmap of study days", show_heatmap),
    ("4", "Manage subjects", manage_subjects),
]


def main() -> None:
    log = StudyLog()
    print(bold(green("\n  Learnter")) + dim("  · grow your focus, one session at a time"))
    while True:
        print()
        for key, label, _ in MENU:
            print(f"  {bold(key)}  {label}")
        print(f"  {bold('0')}  Quit")
        choice = ask("> ").lower()
        if choice in ("0", "q", "quit", "exit"):
            print(dim("See you next session."))
            return
        action = next((fn for key, _, fn in MENU if key == choice), None)
        if action is None:
            print(red("  Pick one of the numbers above."))
            continue
        try:
            action(log)
        except KeyboardInterrupt:
            print(dim("\n  Cancelled."))
        except OSError as error:
            print(red(f"  Could not save to {log.path.name}: {error}"))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(dim("\nBye."))
